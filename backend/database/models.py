from sqlalchemy import Column, Integer, Float, Text, Boolean, ForeignKey, UniqueConstraint, DateTime
from sqlalchemy.orm import DeclarativeBase, relationship
from datetime import datetime, timezone


class Base(DeclarativeBase):
    pass


class Project(Base):
    __tablename__ = "projects"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(Text, nullable=False)
    description = Column(Text, default="")
    board_width_mm = Column(Float, nullable=False, default=100.0)
    board_height_mm = Column(Float, nullable=False, default=100.0)
    num_layers = Column(Integer, nullable=False, default=2)
    grid_resolution_mm = Column(Float, nullable=False, default=0.254)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    design_rules = relationship("DesignRule", back_populates="project", uselist=False, cascade="all, delete-orphan")
    components = relationship("Component", back_populates="project", cascade="all, delete-orphan")
    nets = relationship("Net", back_populates="project", cascade="all, delete-orphan")
    drc_violations = relationship("DRCViolation", back_populates="project", cascade="all, delete-orphan")


class DesignRule(Base):
    __tablename__ = "design_rules"
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False, unique=True)
    min_trace_width_mm = Column(Float, nullable=False, default=0.2)
    min_trace_spacing_mm = Column(Float, nullable=False, default=0.2)
    min_via_diameter_mm = Column(Float, nullable=False, default=0.6)
    min_via_drill_mm = Column(Float, nullable=False, default=0.3)
    min_pad_spacing_mm = Column(Float, nullable=False, default=0.25)
    min_component_spacing_mm = Column(Float, nullable=False, default=0.5)

    project = relationship("Project", back_populates="design_rules")


class Footprint(Base):
    __tablename__ = "footprints"
    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(Text, nullable=False, unique=True)
    width_mm = Column(Float, nullable=False)
    height_mm = Column(Float, nullable=False)
    pin_count = Column(Integer, nullable=False)

    pins = relationship("FootprintPin", back_populates="footprint", cascade="all, delete-orphan")
    components = relationship("Component", back_populates="footprint")


class FootprintPin(Base):
    __tablename__ = "footprint_pins"
    id = Column(Integer, primary_key=True, autoincrement=True)
    footprint_id = Column(Integer, ForeignKey("footprints.id", ondelete="CASCADE"), nullable=False)
    pin_number = Column(Integer, nullable=False)
    name = Column(Text, default="")
    x_offset_mm = Column(Float, nullable=False)
    y_offset_mm = Column(Float, nullable=False)
    pad_width_mm = Column(Float, nullable=False, default=0.5)
    pad_height_mm = Column(Float, nullable=False, default=0.8)
    layer = Column(Integer, nullable=False, default=0)

    footprint = relationship("Footprint", back_populates="pins")


class Component(Base):
    __tablename__ = "components"
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    reference = Column(Text, nullable=False)
    footprint_id = Column(Integer, ForeignKey("footprints.id"), nullable=False)
    x_mm = Column(Float, nullable=False, default=0.0)
    y_mm = Column(Float, nullable=False, default=0.0)
    rotation_deg = Column(Float, nullable=False, default=0.0)
    layer = Column(Integer, nullable=False, default=0)
    is_locked = Column(Boolean, nullable=False, default=False)

    __table_args__ = (UniqueConstraint("project_id", "reference"),)

    project = relationship("Project", back_populates="components")
    footprint = relationship("Footprint", back_populates="components")
    net_pins = relationship("NetPin", back_populates="component", cascade="all, delete-orphan")


class Net(Base):
    __tablename__ = "nets"
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    name = Column(Text, nullable=False)

    __table_args__ = (UniqueConstraint("project_id", "name"),)

    project = relationship("Project", back_populates="nets")
    pins = relationship("NetPin", back_populates="net", cascade="all, delete-orphan")
    traces = relationship("Trace", back_populates="net", cascade="all, delete-orphan")


class NetPin(Base):
    __tablename__ = "net_pins"
    id = Column(Integer, primary_key=True, autoincrement=True)
    net_id = Column(Integer, ForeignKey("nets.id", ondelete="CASCADE"), nullable=False)
    component_id = Column(Integer, ForeignKey("components.id", ondelete="CASCADE"), nullable=False)
    pin_number = Column(Integer, nullable=False)

    __table_args__ = (UniqueConstraint("net_id", "component_id", "pin_number"),)

    net = relationship("Net", back_populates="pins")
    component = relationship("Component", back_populates="net_pins")


class Trace(Base):
    __tablename__ = "traces"
    id = Column(Integer, primary_key=True, autoincrement=True)
    net_id = Column(Integer, ForeignKey("nets.id", ondelete="CASCADE"), nullable=False)
    layer = Column(Integer, nullable=False, default=0)
    width_mm = Column(Float, nullable=False, default=0.2)
    is_locked = Column(Boolean, nullable=False, default=False)

    net = relationship("Net", back_populates="traces")
    segments = relationship("TraceSegment", back_populates="trace", cascade="all, delete-orphan", order_by="TraceSegment.segment_order")
    vias = relationship("Via", back_populates="trace", cascade="all, delete-orphan")


class TraceSegment(Base):
    __tablename__ = "trace_segments"
    id = Column(Integer, primary_key=True, autoincrement=True)
    trace_id = Column(Integer, ForeignKey("traces.id", ondelete="CASCADE"), nullable=False)
    segment_order = Column(Integer, nullable=False)
    x1_mm = Column(Float, nullable=False)
    y1_mm = Column(Float, nullable=False)
    x2_mm = Column(Float, nullable=False)
    y2_mm = Column(Float, nullable=False)

    trace = relationship("Trace", back_populates="segments")


class Via(Base):
    __tablename__ = "vias"
    id = Column(Integer, primary_key=True, autoincrement=True)
    trace_id = Column(Integer, ForeignKey("traces.id", ondelete="CASCADE"), nullable=False)
    x_mm = Column(Float, nullable=False)
    y_mm = Column(Float, nullable=False)
    diameter_mm = Column(Float, nullable=False, default=0.6)
    drill_mm = Column(Float, nullable=False, default=0.3)
    from_layer = Column(Integer, nullable=False)
    to_layer = Column(Integer, nullable=False)

    trace = relationship("Trace", back_populates="vias")


class DRCViolation(Base):
    __tablename__ = "drc_violations"
    id = Column(Integer, primary_key=True, autoincrement=True)
    project_id = Column(Integer, ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    violation_type = Column(Text, nullable=False)
    severity = Column(Text, nullable=False, default="error")
    message = Column(Text, nullable=False)
    x_mm = Column(Float)
    y_mm = Column(Float)
    entity1_type = Column(Text)
    entity1_id = Column(Integer)
    entity2_type = Column(Text)
    entity2_id = Column(Integer)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    project = relationship("Project", back_populates="drc_violations")
