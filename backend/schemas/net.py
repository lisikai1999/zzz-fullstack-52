from pydantic import BaseModel
from typing import Optional


class NetPinCreate(BaseModel):
    component_ref: str
    pin_number: int


class NetCreate(BaseModel):
    name: str
    pins: list[NetPinCreate] = []


class NetPinResponse(BaseModel):
    id: int
    component_id: int
    component_ref: str
    pin_number: int

    class Config:
        from_attributes = True


class NetResponse(BaseModel):
    id: int
    name: str
    pins: list[NetPinResponse] = []

    class Config:
        from_attributes = True


class NetlistImport(BaseModel):
    components: list[dict]
    nets: list[dict]
