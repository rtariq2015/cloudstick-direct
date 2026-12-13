import QtQuick
import QtQuick.Controls as Controls
Controls.Dialog {
    id: control
    required property var theme
    font.family: theme.family; font.pixelSize: theme.bodySize
    palette.window: theme.surface
    palette.windowText: theme.ink
    palette.text: theme.ink
    palette.buttonText: theme.ink
    palette.button: theme.subtle
    padding: 20
    background: Rectangle { color: control.theme.surface; radius: 8; border.color: control.theme.line }
}
