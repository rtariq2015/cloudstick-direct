import QtQuick
import QtQuick.Layouts
Rectangle {
    id: control
    required property var theme
    property string text: ""
    property string severity: "info"
    color: theme.tint; radius: theme.radius
    implicitHeight: copy.implicitHeight + 24
    Body { id: copy; theme: control.theme; anchors.left: parent.left; anchors.right: parent.right
        anchors.verticalCenter: parent.verticalCenter; anchors.margins: 12; text: control.text
        color: control.severity === "error" ? control.theme.danger : control.theme.ink }
}
