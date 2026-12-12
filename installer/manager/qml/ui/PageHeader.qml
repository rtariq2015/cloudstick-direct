import QtQuick
import QtQuick.Layouts

ColumnLayout {
    id: header
    required property var theme
    required property string title
    property string subtitle
    Layout.fillWidth: true
    spacing: 4

    Body {
        theme: header.theme
        Layout.fillWidth: true
        text: header.title
        font.pixelSize: header.theme.titleSize
        font.weight: Font.DemiBold
        font.letterSpacing: -0.6
        Accessible.role: Accessible.Heading
    }

    Body {
        theme: header.theme
        Layout.fillWidth: true
        visible: !!header.subtitle
        text: header.subtitle
        color: header.theme.muted
    }
}
