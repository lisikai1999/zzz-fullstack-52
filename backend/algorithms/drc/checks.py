from dataclasses import dataclass
from typing import Optional
import math

from backend.algorithms.drc.geometry import (
    segment_to_segment_distance, point_to_segment_distance,
    bbox_overlap, midpoint_of_segment
)


@dataclass
class Violation:
    violation_type: str
    severity: str
    message: str
    x_mm: Optional[float] = None
    y_mm: Optional[float] = None
    entity1_type: Optional[str] = None
    entity1_id: Optional[int] = None
    entity2_type: Optional[str] = None
    entity2_id: Optional[int] = None


@dataclass
class TraceData:
    id: int
    net_id: int
    layer: int
    width_mm: float
    segments: list[tuple[float, float, float, float]]


@dataclass
class ViaData:
    id: int
    net_id: int
    x_mm: float
    y_mm: float
    diameter_mm: float
    from_layer: int
    to_layer: int


@dataclass
class PadData:
    component_id: int
    net_id: int
    x_mm: float
    y_mm: float
    width_mm: float
    height_mm: float
    layer: int


@dataclass
class ComponentBBox:
    id: int
    x_mm: float
    y_mm: float
    width_mm: float
    height_mm: float
    layer: int


@dataclass
class DesignRules:
    min_trace_width_mm: float = 0.2
    min_trace_spacing_mm: float = 0.2
    min_via_diameter_mm: float = 0.6
    min_via_drill_mm: float = 0.3
    min_pad_spacing_mm: float = 0.25
    min_component_spacing_mm: float = 0.5
    board_width_mm: float = 100.0
    board_height_mm: float = 100.0


def run_all_checks(
    traces: list[TraceData],
    vias: list[ViaData],
    pads: list[PadData],
    components: list[ComponentBBox],
    rules: DesignRules,
) -> list[Violation]:
    violations = []
    violations.extend(check_trace_width(traces, rules))
    violations.extend(check_trace_spacing(traces, rules))
    violations.extend(check_trace_to_pad_spacing(traces, pads, rules))
    violations.extend(check_via_size(vias, rules))
    violations.extend(check_via_spacing(vias, rules))
    violations.extend(check_via_to_trace_spacing(vias, traces, rules))
    violations.extend(check_shorts(traces, vias, pads))
    violations.extend(check_opens(traces, vias, pads))
    violations.extend(check_component_overlap(components, rules))
    violations.extend(check_boundary(traces, components, rules))
    return violations


def check_trace_width(traces: list[TraceData], rules: DesignRules) -> list[Violation]:
    violations = []
    for trace in traces:
        if trace.width_mm < rules.min_trace_width_mm:
            x, y = None, None
            if trace.segments:
                x, y = midpoint_of_segment(*trace.segments[0])
            violations.append(Violation(
                violation_type="width", severity="error",
                message=f"Trace width {trace.width_mm}mm < minimum {rules.min_trace_width_mm}mm",
                x_mm=x, y_mm=y, entity1_type="trace", entity1_id=trace.id
            ))
    return violations


def check_trace_spacing(traces: list[TraceData], rules: DesignRules) -> list[Violation]:
    violations = []
    for i in range(len(traces)):
        for j in range(i + 1, len(traces)):
            t1, t2 = traces[i], traces[j]
            if t1.net_id == t2.net_id:
                continue
            if t1.layer != t2.layer:
                continue
            for seg1 in t1.segments:
                for seg2 in t2.segments:
                    dist = segment_to_segment_distance(*seg1, *seg2)
                    clearance = dist - (t1.width_mm / 2 + t2.width_mm / 2)
                    if clearance < rules.min_trace_spacing_mm:
                        mx, my = midpoint_of_segment(*seg1)
                        violations.append(Violation(
                            violation_type="spacing", severity="error",
                            message=f"Trace spacing {clearance:.3f}mm < minimum {rules.min_trace_spacing_mm}mm",
                            x_mm=mx, y_mm=my,
                            entity1_type="trace", entity1_id=t1.id,
                            entity2_type="trace", entity2_id=t2.id,
                        ))
                        break
                else:
                    continue
                break
    return violations


def check_trace_to_pad_spacing(traces: list[TraceData], pads: list[PadData], rules: DesignRules) -> list[Violation]:
    violations = []
    for trace in traces:
        for pad in pads:
            if trace.net_id == pad.net_id:
                continue
            if trace.layer != pad.layer:
                continue
            for seg in trace.segments:
                dist = point_to_segment_distance(pad.x_mm, pad.y_mm, *seg)
                pad_radius = max(pad.width_mm, pad.height_mm) / 2
                clearance = dist - trace.width_mm / 2 - pad_radius
                if clearance < rules.min_pad_spacing_mm:
                    violations.append(Violation(
                        violation_type="spacing", severity="error",
                        message=f"Trace-to-pad spacing {clearance:.3f}mm < minimum {rules.min_pad_spacing_mm}mm",
                        x_mm=pad.x_mm, y_mm=pad.y_mm,
                        entity1_type="trace", entity1_id=trace.id,
                        entity2_type="pad", entity2_id=pad.component_id,
                    ))
                    break
    return violations


def check_via_size(vias: list[ViaData], rules: DesignRules) -> list[Violation]:
    violations = []
    for via in vias:
        if via.diameter_mm < rules.min_via_diameter_mm:
            violations.append(Violation(
                violation_type="via_size", severity="error",
                message=f"Via diameter {via.diameter_mm}mm < minimum {rules.min_via_diameter_mm}mm",
                x_mm=via.x_mm, y_mm=via.y_mm,
                entity1_type="via", entity1_id=via.id,
            ))
    return violations


def check_via_spacing(vias: list[ViaData], rules: DesignRules) -> list[Violation]:
    violations = []
    for i in range(len(vias)):
        for j in range(i + 1, len(vias)):
            v1, v2 = vias[i], vias[j]
            if v1.net_id == v2.net_id:
                continue
            dist = math.hypot(v1.x_mm - v2.x_mm, v1.y_mm - v2.y_mm)
            clearance = dist - v1.diameter_mm / 2 - v2.diameter_mm / 2
            if clearance < rules.min_trace_spacing_mm:
                violations.append(Violation(
                    violation_type="spacing", severity="error",
                    message=f"Via-to-via spacing {clearance:.3f}mm < minimum {rules.min_trace_spacing_mm}mm",
                    x_mm=(v1.x_mm + v2.x_mm) / 2, y_mm=(v1.y_mm + v2.y_mm) / 2,
                    entity1_type="via", entity1_id=v1.id,
                    entity2_type="via", entity2_id=v2.id,
                ))
    return violations


def check_via_to_trace_spacing(vias: list[ViaData], traces: list[TraceData], rules: DesignRules) -> list[Violation]:
    violations = []
    for via in vias:
        for trace in traces:
            if via.net_id == trace.net_id:
                continue
            layers_overlap = trace.layer >= min(via.from_layer, via.to_layer) and \
                             trace.layer <= max(via.from_layer, via.to_layer)
            if not layers_overlap:
                continue
            for seg in trace.segments:
                dist = point_to_segment_distance(via.x_mm, via.y_mm, *seg)
                clearance = dist - via.diameter_mm / 2 - trace.width_mm / 2
                if clearance < rules.min_trace_spacing_mm:
                    violations.append(Violation(
                        violation_type="spacing", severity="error",
                        message=f"Via-to-trace spacing {clearance:.3f}mm < minimum {rules.min_trace_spacing_mm}mm",
                        x_mm=via.x_mm, y_mm=via.y_mm,
                        entity1_type="via", entity1_id=via.id,
                        entity2_type="trace", entity2_id=trace.id,
                    ))
                    break
    return violations


def check_shorts(traces: list[TraceData], vias: list[ViaData], pads: list[PadData]) -> list[Violation]:
    """
    Detect short circuits using Union-Find connectivity analysis.
    Traces of the same net are merged. Two different nets become shorted if:
    1. Their trace segments physically intersect or overlap (including width), OR
    2. A trace connects to a pad of a different net.
    Handles diagonal/angled segments with precise intersection tests.
    """
    parent: dict[tuple, tuple] = {}

    def find(x):
        path = []
        while parent.get(x, x) != x:
            path.append(x)
            x = parent.get(x, x)
        for node in path:
            parent[node] = x
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    pad_keys: dict[tuple, PadData] = {}
    for pad in pads:
        key = ("pad", pad.component_id, pad.layer, round(pad.x_mm, 3), round(pad.y_mm, 3))
        pad_keys[key] = pad
        parent[key] = key

    trace_seg_keys: list[tuple[tuple, tuple, TraceData, tuple]] = []
    for trace in traces:
        prev_key = None
        for seg in trace.segments:
            k1 = ("seg", trace.net_id, trace.layer, round(seg[0], 3), round(seg[1], 3))
            k2 = ("seg", trace.net_id, trace.layer, round(seg[2], 3), round(seg[3], 3))
            parent.setdefault(k1, k1)
            parent.setdefault(k2, k2)
            union(k1, k2)
            if prev_key is not None:
                union(prev_key, k1)
            prev_key = k2
            trace_seg_keys.append((k1, k2, trace, seg))

            for key, pad in pad_keys.items():
                if pad.layer != trace.layer:
                    continue
                dist = point_to_segment_distance(pad.x_mm, pad.y_mm, *seg)
                if dist < trace.width_mm / 2 + max(pad.width_mm, pad.height_mm) / 2:
                    union(k1, key)

    for i in range(len(trace_seg_keys)):
        k1_a, k2_a, trace_a, seg_a = trace_seg_keys[i]
        for j in range(i + 1, len(trace_seg_keys)):
            k1_b, k2_b, trace_b, seg_b = trace_seg_keys[j]
            if trace_a.net_id == trace_b.net_id:
                continue
            if trace_a.layer != trace_b.layer:
                continue
            combined_width = (trace_a.width_mm + trace_b.width_mm) / 2
            dist = segment_to_segment_distance(*seg_a, *seg_b)
            if dist < combined_width:
                union(k1_a, k1_b)

    for via in vias:
        via_keys = []
        for layer in range(min(via.from_layer, via.to_layer), max(via.from_layer, via.to_layer) + 1):
            vk = ("via", layer, round(via.x_mm, 3), round(via.y_mm, 3))
            parent.setdefault(vk, vk)
            via_keys.append(vk)
            for k1, k2, trace, seg in trace_seg_keys:
                if trace.layer != layer:
                    continue
                dist = point_to_segment_distance(via.x_mm, via.y_mm, *seg)
                if dist < via.diameter_mm / 2 + trace.width_mm / 2:
                    union(vk, k1)
            for key, pad in pad_keys.items():
                if pad.layer != layer:
                    continue
                d = math.hypot(via.x_mm - pad.x_mm, via.y_mm - pad.y_mm)
                if d < via.diameter_mm / 2 + max(pad.width_mm, pad.height_mm) / 2:
                    union(vk, key)
        for i in range(1, len(via_keys)):
            union(via_keys[0], via_keys[i])

    violations = []
    roots_to_nets: dict[tuple, set[int]] = {}
    for key, pad in pad_keys.items():
        if pad.net_id < 0:
            continue
        root = find(key)
        roots_to_nets.setdefault(root, set()).add(pad.net_id)

    reported: set[tuple] = set()
    for root, net_ids in roots_to_nets.items():
        if len(net_ids) > 1:
            net_list = tuple(sorted(net_ids))
            if net_list in reported:
                continue
            reported.add(net_list)
            violations.append(Violation(
                violation_type="short", severity="error",
                message=f"Short circuit between nets {list(net_list)}",
                entity1_type="net", entity1_id=net_list[0],
                entity2_type="net", entity2_id=net_list[1],
            ))

    return violations


def check_opens(traces: list[TraceData], vias: list[ViaData], pads: list[PadData]) -> list[Violation]:
    parent: dict[tuple, tuple] = {}

    def find(x):
        while parent.get(x, x) != x:
            parent[x] = parent.get(parent[x], parent[x])
            x = parent[x]
        return x

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    pad_by_net: dict[int, list[tuple]] = {}
    for pad in pads:
        key = ("pad", pad.component_id, pad.layer, round(pad.x_mm, 3), round(pad.y_mm, 3))
        parent[key] = key
        pad_by_net.setdefault(pad.net_id, []).append(key)

    for trace in traces:
        seg_keys = []
        for seg in trace.segments:
            k1 = ("seg", trace.net_id, trace.layer, round(seg[0], 3), round(seg[1], 3))
            k2 = ("seg", trace.net_id, trace.layer, round(seg[2], 3), round(seg[3], 3))
            parent.setdefault(k1, k1)
            parent.setdefault(k2, k2)
            union(k1, k2)
            seg_keys.extend([k1, k2])

            for pad_key_list in pad_by_net.get(trace.net_id, []):
                pk = pad_key_list
                p_x, p_y = float(pk[3]), float(pk[4])
                dist = point_to_segment_distance(p_x, p_y, *seg)
                if dist < trace.width_mm / 2 + 0.3:
                    union(k1, pk)

        for i in range(1, len(seg_keys)):
            union(seg_keys[0], seg_keys[i])

    violations = []
    for net_id, pad_keys in pad_by_net.items():
        if len(pad_keys) < 2:
            continue
        roots = set(find(pk) for pk in pad_keys)
        if len(roots) > 1:
            violations.append(Violation(
                violation_type="open", severity="error",
                message=f"Open net: not all pins connected (net has {len(roots)} disconnected groups)",
                entity1_type="net", entity1_id=net_id,
            ))

    return violations


def check_component_overlap(components: list[ComponentBBox], rules: DesignRules) -> list[Violation]:
    violations = []
    spacing = rules.min_component_spacing_mm
    for i in range(len(components)):
        for j in range(i + 1, len(components)):
            c1, c2 = components[i], components[j]
            if c1.layer != c2.layer:
                continue
            if bbox_overlap(c1.x_mm, c1.y_mm, c1.width_mm + spacing, c1.height_mm + spacing,
                            c2.x_mm, c2.y_mm, c2.width_mm + spacing, c2.height_mm + spacing):
                violations.append(Violation(
                    violation_type="overlap", severity="error",
                    message=f"Components overlap or spacing < {spacing}mm",
                    x_mm=(c1.x_mm + c2.x_mm) / 2, y_mm=(c1.y_mm + c2.y_mm) / 2,
                    entity1_type="component", entity1_id=c1.id,
                    entity2_type="component", entity2_id=c2.id,
                ))
    return violations


def check_boundary(traces: list[TraceData], components: list[ComponentBBox], rules: DesignRules) -> list[Violation]:
    violations = []
    bw, bh = rules.board_width_mm, rules.board_height_mm

    for trace in traces:
        for seg in trace.segments:
            for px, py in [(seg[0], seg[1]), (seg[2], seg[3])]:
                if px < 0 or px > bw or py < 0 or py > bh:
                    violations.append(Violation(
                        violation_type="boundary", severity="error",
                        message="Trace extends beyond board boundary",
                        x_mm=px, y_mm=py,
                        entity1_type="trace", entity1_id=trace.id,
                    ))
                    break
            else:
                continue
            break

    for comp in components:
        hw, hh = comp.width_mm / 2, comp.height_mm / 2
        if (comp.x_mm - hw < 0 or comp.x_mm + hw > bw or
                comp.y_mm - hh < 0 or comp.y_mm + hh > bh):
            violations.append(Violation(
                violation_type="boundary", severity="warning",
                message="Component extends beyond board boundary",
                x_mm=comp.x_mm, y_mm=comp.y_mm,
                entity1_type="component", entity1_id=comp.id,
            ))

    return violations
