import QtQuick

Rectangle {
    required property var theme
    color: theme.surface
    radius: theme.cardRadius
}
