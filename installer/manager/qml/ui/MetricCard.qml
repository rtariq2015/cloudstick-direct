import QtQuick
import QtQuick.Layouts

Card {
    id: metric
    required property string title
    required property string value
    property var percent: null
    property bool olderReading: false
    Layout.fillWidth: true
    Layout.fillHeight: true
    Layout.preferredWidth: 1
    implicitHeight: metrics.implicitHeight + 2 * theme.cardPadding

    ColumnLayout {
        id: metrics
        anchors.fill: parent
        anchors.margins: metric.theme.cardPadding
        spacing: 6
        Body { theme: metric.theme; text: metric.title; color: metric.theme.muted; Layout.fillWidth: true }
        Body {
            theme: metric.theme
            text: metric.value
            font.pixelSize: 30
            font.weight: Font.DemiBold
            Layout.fillWidth: true
        }
        Rectangle {
            visible: metric.percent !== null
            Layout.fillWidth: true
            implicitHeight: 4
            radius: 2
            color: metric.theme.line
            Rectangle {
                width: parent.width * Math.max(0, Math.min(100, metric.percent)) / 100
                height: parent.height
                radius: 2
                color: metric.theme.accent
            }
        }
        Body {
            theme: metric.theme
            text: metric.value === "—" ? "Unavailable" : metric.olderReading ? "Older reading" : "Last measured"
            font.pixelSize: metric.theme.secondarySize
            color: metric.theme.muted
            Layout.fillWidth: true
        }
    }
}
