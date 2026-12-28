from google.protobuf import descriptor_pb2 as _descriptor_pb2
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from typing import ClassVar as _ClassVar, Optional as _Optional

DESCRIPTOR: _descriptor.FileDescriptor
FIELD_METADATA_FIELD_NUMBER: _ClassVar[int]
field_metadata: _descriptor.FieldDescriptor
ENUM_VALUE_METADATA_FIELD_NUMBER: _ClassVar[int]
enum_value_metadata: _descriptor.FieldDescriptor

class FieldMetadata(_message.Message):
    __slots__ = ("diy_only", "admin_only", "min_value", "max_value", "unit", "deprecated", "label", "description", "keywords", "since_firmware", "deprecated_since", "oem_fixed_gps", "sensitive")
    DIY_ONLY_FIELD_NUMBER: _ClassVar[int]
    ADMIN_ONLY_FIELD_NUMBER: _ClassVar[int]
    MIN_VALUE_FIELD_NUMBER: _ClassVar[int]
    MAX_VALUE_FIELD_NUMBER: _ClassVar[int]
    UNIT_FIELD_NUMBER: _ClassVar[int]
    DEPRECATED_FIELD_NUMBER: _ClassVar[int]
    LABEL_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    KEYWORDS_FIELD_NUMBER: _ClassVar[int]
    SINCE_FIRMWARE_FIELD_NUMBER: _ClassVar[int]
    DEPRECATED_SINCE_FIELD_NUMBER: _ClassVar[int]
    OEM_FIXED_GPS_FIELD_NUMBER: _ClassVar[int]
    SENSITIVE_FIELD_NUMBER: _ClassVar[int]
    diy_only: bool
    admin_only: bool
    min_value: float
    max_value: float
    unit: str
    deprecated: bool
    label: str
    description: str
    keywords: str
    since_firmware: str
    deprecated_since: str
    oem_fixed_gps: bool
    sensitive: bool
    def __init__(self, diy_only: bool = ..., admin_only: bool = ..., min_value: _Optional[float] = ..., max_value: _Optional[float] = ..., unit: _Optional[str] = ..., deprecated: bool = ..., label: _Optional[str] = ..., description: _Optional[str] = ..., keywords: _Optional[str] = ..., since_firmware: _Optional[str] = ..., deprecated_since: _Optional[str] = ..., oem_fixed_gps: bool = ..., sensitive: bool = ...) -> None: ...
