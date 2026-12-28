from meshtastic.protobuf import channel_pb2 as _channel_pb2
from meshtastic.protobuf import config_pb2 as _config_pb2
from meshtastic.protobuf import field_metadata_pb2 as _field_metadata_pb2
from meshtastic.protobuf import mesh_pb2 as _mesh_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class FactoryProfile(_message.Message):
    __slots__ = ("version", "name", "long_name", "short_name", "config", "module_config", "channels", "canned_messages", "splash", "fixed_position", "ringtone", "event_mode")
    class ConfigDefaults(_message.Message):
        __slots__ = ("device", "position", "network", "lora", "bluetooth", "security")
        class Device(_message.Message):
            __slots__ = ("role", "rebroadcast_mode", "node_info_broadcast_secs", "tzdef")
            ROLE_FIELD_NUMBER: _ClassVar[int]
            REBROADCAST_MODE_FIELD_NUMBER: _ClassVar[int]
            NODE_INFO_BROADCAST_SECS_FIELD_NUMBER: _ClassVar[int]
            TZDEF_FIELD_NUMBER: _ClassVar[int]
            role: _config_pb2.Config.DeviceConfig.Role
            rebroadcast_mode: _config_pb2.Config.DeviceConfig.RebroadcastMode
            node_info_broadcast_secs: int
            tzdef: str
            def __init__(self, role: _Optional[_Union[_config_pb2.Config.DeviceConfig.Role, str]] = ..., rebroadcast_mode: _Optional[_Union[_config_pb2.Config.DeviceConfig.RebroadcastMode, str]] = ..., node_info_broadcast_secs: _Optional[int] = ..., tzdef: _Optional[str] = ...) -> None: ...
        class Position(_message.Message):
            __slots__ = ("position_broadcast_secs", "position_broadcast_smart_enabled", "gps_mode")
            POSITION_BROADCAST_SECS_FIELD_NUMBER: _ClassVar[int]
            POSITION_BROADCAST_SMART_ENABLED_FIELD_NUMBER: _ClassVar[int]
            GPS_MODE_FIELD_NUMBER: _ClassVar[int]
            position_broadcast_secs: int
            position_broadcast_smart_enabled: bool
            gps_mode: _config_pb2.Config.PositionConfig.GpsMode
            def __init__(self, position_broadcast_secs: _Optional[int] = ..., position_broadcast_smart_enabled: bool = ..., gps_mode: _Optional[_Union[_config_pb2.Config.PositionConfig.GpsMode, str]] = ...) -> None: ...
        class Network(_message.Message):
            __slots__ = ("wifi_enabled", "wifi_ssid", "wifi_psk")
            WIFI_ENABLED_FIELD_NUMBER: _ClassVar[int]
            WIFI_SSID_FIELD_NUMBER: _ClassVar[int]
            WIFI_PSK_FIELD_NUMBER: _ClassVar[int]
            wifi_enabled: bool
            wifi_ssid: str
            wifi_psk: str
            def __init__(self, wifi_enabled: bool = ..., wifi_ssid: _Optional[str] = ..., wifi_psk: _Optional[str] = ...) -> None: ...
        class LoRa(_message.Message):
            __slots__ = ("modem_preset", "region", "hop_limit", "tx_enabled", "tx_power", "channel_num", "ignore_mqtt", "config_ok_to_mqtt")
            MODEM_PRESET_FIELD_NUMBER: _ClassVar[int]
            REGION_FIELD_NUMBER: _ClassVar[int]
            HOP_LIMIT_FIELD_NUMBER: _ClassVar[int]
            TX_ENABLED_FIELD_NUMBER: _ClassVar[int]
            TX_POWER_FIELD_NUMBER: _ClassVar[int]
            CHANNEL_NUM_FIELD_NUMBER: _ClassVar[int]
            IGNORE_MQTT_FIELD_NUMBER: _ClassVar[int]
            CONFIG_OK_TO_MQTT_FIELD_NUMBER: _ClassVar[int]
            modem_preset: _config_pb2.Config.LoRaConfig.ModemPreset
            region: _config_pb2.Config.LoRaConfig.RegionCode
            hop_limit: int
            tx_enabled: bool
            tx_power: int
            channel_num: int
            ignore_mqtt: bool
            config_ok_to_mqtt: bool
            def __init__(self, modem_preset: _Optional[_Union[_config_pb2.Config.LoRaConfig.ModemPreset, str]] = ..., region: _Optional[_Union[_config_pb2.Config.LoRaConfig.RegionCode, str]] = ..., hop_limit: _Optional[int] = ..., tx_enabled: bool = ..., tx_power: _Optional[int] = ..., channel_num: _Optional[int] = ..., ignore_mqtt: bool = ..., config_ok_to_mqtt: bool = ...) -> None: ...
        class Bluetooth(_message.Message):
            __slots__ = ("mode", "fixed_pin")
            MODE_FIELD_NUMBER: _ClassVar[int]
            FIXED_PIN_FIELD_NUMBER: _ClassVar[int]
            mode: _config_pb2.Config.BluetoothConfig.PairingMode
            fixed_pin: int
            def __init__(self, mode: _Optional[_Union[_config_pb2.Config.BluetoothConfig.PairingMode, str]] = ..., fixed_pin: _Optional[int] = ...) -> None: ...
        class Security(_message.Message):
            __slots__ = ("admin_key", "is_managed")
            ADMIN_KEY_FIELD_NUMBER: _ClassVar[int]
            IS_MANAGED_FIELD_NUMBER: _ClassVar[int]
            admin_key: _containers.RepeatedScalarFieldContainer[bytes]
            is_managed: bool
            def __init__(self, admin_key: _Optional[_Iterable[bytes]] = ..., is_managed: bool = ...) -> None: ...
        DEVICE_FIELD_NUMBER: _ClassVar[int]
        POSITION_FIELD_NUMBER: _ClassVar[int]
        NETWORK_FIELD_NUMBER: _ClassVar[int]
        LORA_FIELD_NUMBER: _ClassVar[int]
        BLUETOOTH_FIELD_NUMBER: _ClassVar[int]
        SECURITY_FIELD_NUMBER: _ClassVar[int]
        device: FactoryProfile.ConfigDefaults.Device
        position: FactoryProfile.ConfigDefaults.Position
        network: FactoryProfile.ConfigDefaults.Network
        lora: FactoryProfile.ConfigDefaults.LoRa
        bluetooth: FactoryProfile.ConfigDefaults.Bluetooth
        security: FactoryProfile.ConfigDefaults.Security
        def __init__(self, device: _Optional[_Union[FactoryProfile.ConfigDefaults.Device, _Mapping]] = ..., position: _Optional[_Union[FactoryProfile.ConfigDefaults.Position, _Mapping]] = ..., network: _Optional[_Union[FactoryProfile.ConfigDefaults.Network, _Mapping]] = ..., lora: _Optional[_Union[FactoryProfile.ConfigDefaults.LoRa, _Mapping]] = ..., bluetooth: _Optional[_Union[FactoryProfile.ConfigDefaults.Bluetooth, _Mapping]] = ..., security: _Optional[_Union[FactoryProfile.ConfigDefaults.Security, _Mapping]] = ...) -> None: ...
    class ModuleConfigDefaults(_message.Message):
        __slots__ = ("mqtt",)
        class Mqtt(_message.Message):
            __slots__ = ("enabled", "address", "username", "password", "encryption_enabled", "tls_enabled", "root")
            ENABLED_FIELD_NUMBER: _ClassVar[int]
            ADDRESS_FIELD_NUMBER: _ClassVar[int]
            USERNAME_FIELD_NUMBER: _ClassVar[int]
            PASSWORD_FIELD_NUMBER: _ClassVar[int]
            ENCRYPTION_ENABLED_FIELD_NUMBER: _ClassVar[int]
            TLS_ENABLED_FIELD_NUMBER: _ClassVar[int]
            ROOT_FIELD_NUMBER: _ClassVar[int]
            enabled: bool
            address: str
            username: str
            password: str
            encryption_enabled: bool
            tls_enabled: bool
            root: str
            def __init__(self, enabled: bool = ..., address: _Optional[str] = ..., username: _Optional[str] = ..., password: _Optional[str] = ..., encryption_enabled: bool = ..., tls_enabled: bool = ..., root: _Optional[str] = ...) -> None: ...
        MQTT_FIELD_NUMBER: _ClassVar[int]
        mqtt: FactoryProfile.ModuleConfigDefaults.Mqtt
        def __init__(self, mqtt: _Optional[_Union[FactoryProfile.ModuleConfigDefaults.Mqtt, _Mapping]] = ...) -> None: ...
    class EventMode(_message.Message):
        __slots__ = ("hop_limit", "edition")
        HOP_LIMIT_FIELD_NUMBER: _ClassVar[int]
        EDITION_FIELD_NUMBER: _ClassVar[int]
        hop_limit: int
        edition: _mesh_pb2.FirmwareEdition
        def __init__(self, hop_limit: _Optional[int] = ..., edition: _Optional[_Union[_mesh_pb2.FirmwareEdition, str]] = ...) -> None: ...
    class FixedPosition(_message.Message):
        __slots__ = ("latitude_i", "longitude_i", "altitude")
        LATITUDE_I_FIELD_NUMBER: _ClassVar[int]
        LONGITUDE_I_FIELD_NUMBER: _ClassVar[int]
        ALTITUDE_FIELD_NUMBER: _ClassVar[int]
        latitude_i: int
        longitude_i: int
        altitude: int
        def __init__(self, latitude_i: _Optional[int] = ..., longitude_i: _Optional[int] = ..., altitude: _Optional[int] = ...) -> None: ...
    class OemSplash(_message.Message):
        __slots__ = ("text", "font_size", "image_width", "image_height", "image_xbm")
        class FontSize(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
            __slots__ = ()
            SMALL: _ClassVar[FactoryProfile.OemSplash.FontSize]
            MEDIUM: _ClassVar[FactoryProfile.OemSplash.FontSize]
            LARGE: _ClassVar[FactoryProfile.OemSplash.FontSize]
        SMALL: FactoryProfile.OemSplash.FontSize
        MEDIUM: FactoryProfile.OemSplash.FontSize
        LARGE: FactoryProfile.OemSplash.FontSize
        TEXT_FIELD_NUMBER: _ClassVar[int]
        FONT_SIZE_FIELD_NUMBER: _ClassVar[int]
        IMAGE_WIDTH_FIELD_NUMBER: _ClassVar[int]
        IMAGE_HEIGHT_FIELD_NUMBER: _ClassVar[int]
        IMAGE_XBM_FIELD_NUMBER: _ClassVar[int]
        text: str
        font_size: FactoryProfile.OemSplash.FontSize
        image_width: int
        image_height: int
        image_xbm: bytes
        def __init__(self, text: _Optional[str] = ..., font_size: _Optional[_Union[FactoryProfile.OemSplash.FontSize, str]] = ..., image_width: _Optional[int] = ..., image_height: _Optional[int] = ..., image_xbm: _Optional[bytes] = ...) -> None: ...
    VERSION_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    LONG_NAME_FIELD_NUMBER: _ClassVar[int]
    SHORT_NAME_FIELD_NUMBER: _ClassVar[int]
    CONFIG_FIELD_NUMBER: _ClassVar[int]
    MODULE_CONFIG_FIELD_NUMBER: _ClassVar[int]
    CHANNELS_FIELD_NUMBER: _ClassVar[int]
    CANNED_MESSAGES_FIELD_NUMBER: _ClassVar[int]
    SPLASH_FIELD_NUMBER: _ClassVar[int]
    FIXED_POSITION_FIELD_NUMBER: _ClassVar[int]
    RINGTONE_FIELD_NUMBER: _ClassVar[int]
    EVENT_MODE_FIELD_NUMBER: _ClassVar[int]
    version: int
    name: str
    long_name: str
    short_name: str
    config: FactoryProfile.ConfigDefaults
    module_config: FactoryProfile.ModuleConfigDefaults
    channels: _containers.RepeatedCompositeFieldContainer[_channel_pb2.ChannelSettings]
    canned_messages: str
    splash: FactoryProfile.OemSplash
    fixed_position: FactoryProfile.FixedPosition
    ringtone: str
    event_mode: FactoryProfile.EventMode
    def __init__(self, version: _Optional[int] = ..., name: _Optional[str] = ..., long_name: _Optional[str] = ..., short_name: _Optional[str] = ..., config: _Optional[_Union[FactoryProfile.ConfigDefaults, _Mapping]] = ..., module_config: _Optional[_Union[FactoryProfile.ModuleConfigDefaults, _Mapping]] = ..., channels: _Optional[_Iterable[_Union[_channel_pb2.ChannelSettings, _Mapping]]] = ..., canned_messages: _Optional[str] = ..., splash: _Optional[_Union[FactoryProfile.OemSplash, _Mapping]] = ..., fixed_position: _Optional[_Union[FactoryProfile.FixedPosition, _Mapping]] = ..., ringtone: _Optional[str] = ..., event_mode: _Optional[_Union[FactoryProfile.EventMode, _Mapping]] = ...) -> None: ...
