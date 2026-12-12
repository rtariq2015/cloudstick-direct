import QtQuick
import QtQuick.Controls
TextField {
    id: control
    required property var theme
    implicitHeight: theme.controlHeight
    font.family: theme.family; font.pixelSize: theme.bodySize
    color: theme.ink; placeholderTextColor: theme.muted
    selectByMouse: true
    background: Rectangle {
        color: control.theme.surface; radius: control.theme.radius
        border.color: control.activeFocus ? control.theme.accent : control.theme.line
        border.width: control.activeFocus ? 2 : 1
    }
}
