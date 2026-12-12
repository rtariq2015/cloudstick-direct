import QtQuick
import QtQuick.Controls
ComboBox {
    id: control
    required property var theme
    implicitHeight: theme.controlHeight
    rightPadding: 34
    indicator: Text {
        anchors.right: parent.right
        anchors.rightMargin: 12
        anchors.verticalCenter: parent.verticalCenter
        text: "⌄"
        color: control.theme.muted
        font.pixelSize: 17
    }
    font.family: theme.family; font.pixelSize: theme.bodySize
    palette.text: theme.ink
    palette.buttonText: theme.ink
    palette.base: theme.surface
    palette.window: theme.surface
    palette.windowText: theme.ink
    palette.highlight: theme.tint
    palette.highlightedText: theme.ink
    background: Rectangle {
        radius: control.theme.radius; color: control.theme.surface
        border.color: control.activeFocus ? control.theme.accent : control.theme.line
        border.width: control.activeFocus ? 2 : 1
    }
}
