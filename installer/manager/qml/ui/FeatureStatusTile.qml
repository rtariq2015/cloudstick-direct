import QtQuick
import QtQuick.Layouts

Rectangle {
    id: tile
    required property var theme
    required property string kind
    required property string title
    required property string statusText
    property string detail
    property bool active: false
    Layout.fillWidth: true
    Layout.preferredWidth: 1
    Layout.fillHeight: true
    implicitHeight: content.implicitHeight + 24
    color: theme.subtle
    radius: theme.radius

    ColumnLayout {
        id: content
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: 12
        spacing: 4
        Icon { kind: tile.kind; dark: tile.theme.dark }
        Body { theme: tile.theme; text: tile.title; font.weight: Font.DemiBold; Layout.fillWidth: true }
        Body {
            theme: tile.theme
            text: tile.statusText
            color: tile.active ? tile.theme.success : tile.theme.muted
            font.pixelSize: tile.theme.secondarySize
            Layout.fillWidth: true
        }
        Body {
            visible: !!tile.detail
            theme: tile.theme
            text: tile.detail
            color: tile.theme.muted
            font.pixelSize: tile.theme.secondarySize
            Layout.fillWidth: true
        }
    }
}
