import QtQuick
import QtQuick.Controls.Basic as Controls
Controls.Button {
    id: control
    required property var theme
    property bool emphasis: false
    property bool quiet: false
    implicitHeight: theme.controlHeight
    implicitWidth: contentItem.implicitWidth + (quiet ? 16 : 32)
    leftPadding: quiet ? 8 : 16; rightPadding: leftPadding
    font.family: theme.family; font.pixelSize: theme.bodySize
    font.weight: Font.Medium
    Accessible.name: text
    activeFocusOnTab: true
    contentItem: Text {
        text: control.text; textFormat: Text.PlainText; font: control.font
        color: !control.enabled ? control.theme.muted : control.emphasis ? control.theme.accentText : control.theme.ink
        horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
    }
    background: Rectangle {
        radius: control.theme.radius
        color: !control.enabled ? control.theme.subtle : control.emphasis ? control.theme.accent : control.down ? control.theme.tint : control.hovered ? control.theme.subtle : control.quiet ? "transparent" : control.theme.surface
        border.color: control.activeFocus ? (control.emphasis ? control.theme.accentText : control.theme.accent) : control.emphasis ? control.theme.accent : control.quiet ? "transparent" : control.theme.line
        border.width: control.activeFocus ? 2 : 1
        opacity: control.enabled ? 1 : 0.65
        Behavior on color { ColorAnimation { duration: 100 } }
    }
}
