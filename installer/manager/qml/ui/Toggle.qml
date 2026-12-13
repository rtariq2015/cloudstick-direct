import QtQuick
import QtQuick.Controls
CheckBox {
    id: control
    required property var theme
    font.family: theme.family; font.pixelSize: theme.bodySize
    contentItem: Text {
        text: control.text; textFormat: Text.PlainText
        color: control.enabled ? control.theme.ink : control.theme.muted
        font: control.font; wrapMode: Text.WordWrap
        leftPadding: control.indicator.width + control.spacing
        verticalAlignment: Text.AlignVCenter
    }
}
