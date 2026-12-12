import QtQuick
QtObject {
    property bool dark: false
    readonly property string family: "Inter"
    readonly property color bg: dark ? "#202020" : "#f3f3f3"
    readonly property color surface: dark ? "#2b2b2b" : "#ffffff"
    readonly property color subtle: dark ? "#323232" : "#f9f9f9"
    readonly property color line: dark ? "#484848" : "#dedede"
    readonly property color ink: dark ? "#f5f5f5" : "#202020"
    readonly property color muted: dark ? "#bdbdbd" : "#5c5c5c"
    readonly property color accent: dark ? "#8ecbff" : "#005a9e"
    readonly property color accentText: dark ? "#102536" : "#ffffff"
    readonly property color tint: dark ? "#263d4e" : "#e7f1f9"
    readonly property color success: dark ? "#8cdbab" : "#146c3a"
    readonly property color danger: dark ? "#ffb4b4" : "#a4262c"
    readonly property color warning: dark ? "#f3d08b" : "#815600"
    readonly property int controlHeight: 44
    readonly property int bodySize: 14
    readonly property int secondarySize: 13
    readonly property int sectionSize: 19
    readonly property int titleSize: 28
    readonly property int radius: 6
}
