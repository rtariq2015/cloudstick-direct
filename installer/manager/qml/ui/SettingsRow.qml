import QtQuick
import QtQuick.Layouts

Card {
    id: row
    required property string kind
    required property string title
    property string description
    default property alias controls: controlRow.data
    Layout.fillWidth: true
    implicitHeight: content.implicitHeight + 32

    RowLayout {
        id: content
        anchors.fill: parent
        anchors.margins: 16
        spacing: 12
        IconBadge { theme: row.theme; kind: row.kind; size: 40 }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Body { theme: row.theme; text: row.title; font.weight: Font.DemiBold; Layout.fillWidth: true }
            Body { theme: row.theme; text: row.description; visible: !!text; color: row.theme.muted; Layout.fillWidth: true }
        }
        RowLayout { id: controlRow; spacing: 6 }
    }
}
