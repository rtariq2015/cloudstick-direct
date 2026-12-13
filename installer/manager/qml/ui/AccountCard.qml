import QtQuick
import QtQuick.Layouts

Card {
    id: card
    required property string kind
    required property string title
    required property string description
    default property alias actions: actionRow.data
    Layout.fillWidth: true
    implicitHeight: cardBody.implicitHeight + 32

    ColumnLayout {
        id: cardBody
        anchors.fill: parent
        anchors.margins: 16
        spacing: 10
        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            IconBadge { theme: card.theme; kind: card.kind; size: 42 }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 4
                Body { theme: card.theme; text: card.title; font.pixelSize: card.theme.sectionSize; font.weight: Font.DemiBold; Layout.fillWidth: true }
                Body { theme: card.theme; text: card.description; color: card.theme.muted; Layout.fillWidth: true }
            }
        }
        Flow { id: actionRow; Layout.fillWidth: true; spacing: 8 }
    }
}
