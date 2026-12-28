import QtQuick
import QtQuick.Layouts

RowLayout {
    id: steps
    required property var theme
    required property int current
    required property int count
    Layout.fillWidth: true
    spacing: 6
    Accessible.name: "Step " + (current + 1) + " of " + count

    Repeater {
        model: steps.count
        Rectangle {
            required property int index
            Layout.fillWidth: true
            implicitHeight: 4
            radius: 2
            color: index <= steps.current ? steps.theme.accent : steps.theme.line
        }
    }
}
