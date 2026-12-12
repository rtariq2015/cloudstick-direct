import QtQuick
Rectangle {
    required property var theme
    color: theme.surface
    radius: 8
    border.color: theme.line
}
