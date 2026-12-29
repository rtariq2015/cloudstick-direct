import QtQuick
import QtQuick.Layouts
ColumnLayout {
    id: control
    required property var theme
    property string title: "Advanced details"
    property bool expanded: false
    default property alias details: body.data
    spacing: 10
    Button { theme: control.theme; quiet: true; text: (control.expanded ? "Hide " : "Show ") + control.title
        onClicked: control.expanded = !control.expanded }
    ColumnLayout { id: body; visible: control.expanded; Layout.fillWidth: true; spacing: 10 }
}
