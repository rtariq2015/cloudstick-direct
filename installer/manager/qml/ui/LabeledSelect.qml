import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: control
    required property var theme
    property string caption
    property alias model: select.model
    property alias currentIndex: select.currentIndex
    property alias controlName: select.objectName
    signal chosen(int index)
    spacing: 5

    Body { theme: control.theme; text: control.caption; color: control.theme.muted }
    Select {
        id: select
        theme: control.theme
        Layout.fillWidth: true
        Accessible.name: control.caption
        onActivated: index => control.chosen(index)
    }
}
