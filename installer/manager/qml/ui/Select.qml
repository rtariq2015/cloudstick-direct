import QtQuick
import QtQuick.Controls.Basic as Basic

Basic.ComboBox {
    id: control
    required property var theme
    readonly property int choiceHeight: 42
    implicitHeight: theme.controlHeight
    leftPadding: 12
    rightPadding: 34
    font.family: theme.family
    font.pixelSize: theme.bodySize
    palette.text: theme.ink
    palette.buttonText: theme.ink
    palette.base: theme.surface
    palette.window: theme.surface
    palette.windowText: theme.ink
    palette.highlight: theme.tint
    palette.highlightedText: theme.ink

    indicator: Text {
        anchors.right: parent.right
        anchors.rightMargin: 12
        anchors.verticalCenter: parent.verticalCenter
        text: "⌄"
        color: control.theme.muted
        font.pixelSize: 17
    }

    background: Rectangle {
        implicitWidth: 144
        radius: control.theme.radius
        color: control.theme.surface
        border.color: control.activeFocus ? control.theme.accent : control.theme.line
        border.width: control.activeFocus ? 2 : 1
    }

    delegate: Basic.ItemDelegate {
        id: option
        required property int index
        required property var model
        text: control.textRole ? model[control.textRole] : model.modelData
        width: options.width
        implicitHeight: control.choiceHeight
        padding: 10
        font: control.font
        highlighted: control.highlightedIndex === index
        contentItem: Text {
            text: option.text
            textFormat: Text.PlainText
            font: option.font
            color: control.theme.ink
            elide: Text.ElideRight
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: 5
            color: option.highlighted || option.down ? control.theme.tint :
                   option.hovered ? control.theme.subtle : "transparent"
            Rectangle {
                visible: option.index === control.currentIndex
                anchors.left: parent.left
                anchors.verticalCenter: parent.verticalCenter
                width: 3
                height: 18
                radius: 2
                color: control.theme.accent
            }
        }
    }

    FontMetrics { id: choiceFont; font: control.font }

    // Fluent's image-backed popup follows the OS scheme independently of Manager.
    popup: Basic.Popup {
        id: menu
        popupType: Basic.Popup.Item
        readonly property var overlay: control.Basic.Overlay.overlay
        readonly property real controlTop: overlay ? control.mapToItem(overlay, 0, 0).y : 0
        readonly property real above: Math.max(0, controlTop - margins)
        readonly property real below: overlay ? Math.max(0, overlay.height - controlTop - control.height - margins) : 0
        readonly property real desiredHeight: Math.min(280, control.count * control.choiceHeight + 2 * padding)
        readonly property bool openAbove: below < desiredHeight && above > below
        y: openAbove ? -height : control.height
        width: {
            if (!overlay) return control.width
            let fitting = Math.max(224, control.width)
            if (visible) {
                for (let index = 0; index < Math.min(control.count, 64); ++index)
                    fitting = Math.max(fitting, Math.min(480, choiceFont.advanceWidth(control.textAt(index)) + 36))
            }
            return Math.min(overlay.width - 2 * margins, fitting)
        }
        height: Math.min(desiredHeight, openAbove ? above : below)
        margins: 8
        padding: 4
        palette: control.palette
        closePolicy: Basic.Popup.CloseOnEscape | Basic.Popup.CloseOnPressOutsideParent

        background: Rectangle {
            color: control.theme.surface
            radius: control.theme.radius
            border.color: control.theme.line
        }

        contentItem: ListView {
            id: options
            clip: true
            model: control.delegateModel
            currentIndex: control.highlightedIndex
            highlightMoveDuration: 0
            boundsBehavior: Flickable.StopAtBounds
            Basic.ScrollBar.vertical: Basic.ScrollBar {
                policy: options.contentHeight > options.height ? Basic.ScrollBar.AsNeeded : Basic.ScrollBar.AlwaysOff
            }
        }
    }
}
