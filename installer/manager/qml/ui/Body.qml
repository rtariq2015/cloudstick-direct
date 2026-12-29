import QtQuick
import QtQuick.Controls
Label {
    required property var theme
    textFormat: Text.PlainText
    color: theme.ink
    font.family: theme.family
    font.pixelSize: theme.bodySize
    wrapMode: Text.WordWrap
}
