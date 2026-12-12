import QtQuick

QtObject {
    property bool dark: false
    readonly property string family: "Inter"
    readonly property color bg: dark ? "#16191f" : "#f4f6fa"
    readonly property color sidebar: dark ? "#1c212a" : "#e8eef7"
    readonly property color surface: dark ? "#222832" : "#ffffff"
    readonly property color subtle: dark ? "#2b323d" : "#edf2f8"
    readonly property color line: dark ? "#394150" : "#d7e0eb"
    readonly property color ink: dark ? "#f1f4f9" : "#182230"
    readonly property color muted: dark ? "#a6b2c4" : "#536579"
    readonly property color accent: dark ? "#91b5f8" : "#2563eb"
    readonly property color accentText: dark ? "#142032" : "#ffffff"
    readonly property color tint: dark ? "#26354c" : "#e8eef7"
    readonly property color success: dark ? "#80d5ae" : "#16835d"
    readonly property color danger: dark ? "#ffb4b4" : "#a4262c"
    readonly property color warning: dark ? "#edb66a" : "#915800"
    readonly property int controlHeight: 44
    readonly property int bodySize: 15
    readonly property int secondarySize: 13
    readonly property int sectionSize: 19
    readonly property int titleSize: 30
    readonly property int radius: 8
    readonly property int cardRadius: 14
    readonly property int cardPadding: 20
    readonly property int gap: 16
}
