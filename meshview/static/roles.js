// The names that the Meshtastic apps give to roles, the same in every language. Pages use
// mv.roleName; the kiosk has no ui.js and reads this. web.py has the same names for its pictures.
// A Map, because a role from the mesh could be named like a property of an object, such as
// "constructor".
window.ROLE_NAMES = new Map([
    ["CLIENT", "Client"],
    ["CLIENT_BASE", "Client Base"],
    ["CLIENT_HIDDEN", "Client Hidden"],
    ["CLIENT_MUTE", "Client Mute"],
    ["LOST_AND_FOUND", "Lost and Found"],
    ["REPEATER", "Repeater"],
    ["ROUTER", "Router"],
    ["ROUTER_CLIENT", "Router Client"],
    ["ROUTER_LATE", "Router Late"],
    ["SENSOR", "Sensor"],
    ["TAK", "TAK"],
    ["TAK_TRACKER", "TAK Tracker"],
    ["TRACKER", "Tracker"],
]);
