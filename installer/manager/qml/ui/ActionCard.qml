import QtQuick
import QtQuick.Layouts

Card {
    id: card
    required property string kind
    required property string title
    required property string description
    property string actionText: "Open"
    property bool primary: false
    signal activated
    Layout.fillWidth: true
    Layout.preferredWidth: 1
    implicitHeight: content.implicitHeight + 2 * theme.cardPadding

    GridLayout {
        id: content
        anchors.fill: parent
        anchors.margins: card.theme.cardPadding
        columns: card.primary && card.width >= 480 ? 3 : 1
        rowSpacing: 8
        columnSpacing: 12
        IconBadge { theme: card.theme; kind: card.kind; size: card.primary ? 60 : 42 }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Body { theme: card.theme; text: card.title; font.pixelSize: card.theme.sectionSize; font.weight: Font.DemiBold; Layout.fillWidth: true }
            Body { theme: card.theme; text: card.description; color: card.theme.muted; Layout.fillWidth: true }
        }
        Button {
            theme: card.theme
            text: card.actionText
            Accessible.name: card.title
            emphasis: card.primary
            onClicked: card.activated()
        }
    }
}
