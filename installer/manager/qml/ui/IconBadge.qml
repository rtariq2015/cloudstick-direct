import QtQuick

Rectangle {
    id: badge
    required property var theme
    required property string kind
    property int size: 44
    property int glyphSize: Math.round(size * 0.52)
    implicitWidth: size
    implicitHeight: size
    radius: Math.round(size * 0.27)
    color: theme.tint

    Icon {
        anchors.centerIn: parent
        kind: badge.kind
        dark: badge.theme.dark
        width: badge.glyphSize
        height: width
    }
}
