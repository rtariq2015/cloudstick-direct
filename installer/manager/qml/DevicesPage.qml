import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "ui" as Ui

ColumnLayout {
    id: root
    required property var shell
    required property var bridge
    readonly property var theme: shell.designTheme
    readonly property var state: bridge.state
    spacing: theme.gap

    component Copy: Ui.Body { theme: root.theme }
    component Action: Ui.Button { theme: root.theme }
    component Card: Ui.Card { theme: root.theme }
    component Icon: Ui.Icon { dark: root.shell.dark }

    RowLayout {
        Layout.fillWidth: true
        Ui.PageHeader { theme: root.theme; title: "My devices"; subtitle: "Check and manage your CloudStick devices." }
        Action {
            objectName: "addDevice"
            text: "Add device"
            emphasis: true
            enabled: !root.state.busy
            onClicked: root.bridge.openEnrollment()
        }
    }

    GridLayout {
        id: grid
        readonly property bool stacked: root.width < 680
        Layout.fillWidth: true
        columns: stacked ? 1 : 2
        columnSpacing: 14
        rowSpacing: 14

        Card {
            Layout.fillWidth: true
            Layout.preferredWidth: grid.stacked ? 1 : 280
            Layout.alignment: Qt.AlignTop
            implicitHeight: saved.implicitHeight + 2 * root.theme.cardPadding
            ColumnLayout {
                id: saved
                anchors.fill: parent
                anchors.margins: root.theme.cardPadding
                spacing: 9
                Copy {
                    text: "Saved devices"
                    font.pixelSize: root.theme.sectionSize
                    font.weight: Font.DemiBold
                    Layout.fillWidth: true
                }
                Copy {
                    visible: !root.state.names.length
                    text: "Add your Raspberry Pi to manage it here."
                    color: root.theme.muted
                    Layout.fillWidth: true
                }
                Repeater {
                    model: root.state.rows
                    delegate: Button {
                        id: row
                        required property var modelData
                        property int modifiers: 0
                        readonly property bool selected: root.state.selection.indexOf(modelData.name) >= 0
                        objectName: "device_" + modelData.name
                        Layout.fillWidth: true
                        implicitHeight: contents.implicitHeight + 20
                        Accessible.name: modelData.label + ", " + modelData.receipt
                        Accessible.role: Accessible.CheckBox
                        Accessible.checkable: true
                        Accessible.checked: selected
                        background: Rectangle {
                            radius: 8
                            color: row.selected ? root.theme.tint : row.hovered ? root.theme.subtle : "transparent"
                            border.color: row.activeFocus ? root.theme.accent : "transparent"
                        }
                        contentItem: RowLayout {
                            id: contents
                            spacing: 9
                            Ui.IconBadge { theme: root.theme; kind: "Devices"; size: 36 }
                            ColumnLayout {
                                Layout.fillWidth: true
                                spacing: 2
                                Copy { text: row.modelData.label; font.weight: Font.DemiBold; Layout.fillWidth: true }
                                Copy { text: row.modelData.receipt; font.pixelSize: root.theme.secondarySize; color: root.theme.muted; Layout.fillWidth: true }
                            }
                        }
                        onClicked: root.bridge.selectRow(modelData.name, (modifiers & Qt.ControlModifier) !== 0,
                                                        (modifiers & Qt.ShiftModifier) !== 0)
                        TapHandler { acceptedButtons: Qt.LeftButton; onPressedChanged: if (pressed) row.modifiers = point.modifiers }
                        Keys.onPressed: event => { row.modifiers = event.modifiers }
                    }
                }
            }
        }

        Card {
            Layout.fillWidth: true
            Layout.preferredWidth: grid.stacked ? 1 : 525
            Layout.alignment: Qt.AlignTop
            implicitHeight: selected.implicitHeight + 2 * root.theme.cardPadding
            ColumnLayout {
                id: selected
                anchors.fill: parent
                anchors.margins: root.theme.cardPadding
                spacing: 12
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12
                    Ui.IconBadge { theme: root.theme; kind: "Devices" }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4
                        Copy {
                            text: root.state.selectedLabel || "Select one device"
                            font.pixelSize: root.theme.sectionSize
                            font.weight: Font.DemiBold
                            Layout.fillWidth: true
                        }
                        Copy {
                            text: root.state.busy ? "Checking device…" : root.state.identityIssue ? "Registered device" :
                                  root.state.deviceCheck || (root.state.selected ? "Connection check pending" :
                                                                                "Choose a saved device to view its details.")
                            color: root.theme.muted
                            font.pixelSize: root.theme.secondarySize
                            Layout.fillWidth: true
                        }
                    }
                }
                Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: root.theme.line; visible: !!root.state.selected }
                RowLayout {
                    visible: root.state.identityIssue
                    Layout.fillWidth: true
                    spacing: 10
                    Icon { kind: "Diagnostics" }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4
                        Copy {
                            Layout.fillWidth: true
                            color: root.theme.warning
                            font.weight: Font.DemiBold
                            text: "Identity needs verification"
                        }
                        Copy {
                            Layout.fillWidth: true
                            color: root.theme.muted
                            text: "Confirm this is your Raspberry Pi before reconnecting."
                        }
                    }
                }
                Action {
                    objectName: "reviewDeviceIdentity"
                    text: "Verify device identity"
                    emphasis: true
                    visible: root.state.identityIssue
                    Layout.fillWidth: true
                    onClicked: identity.open()
                }
                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    Action {
                        objectName: "testConnection"
                        text: "Check device"
                        visible: !!root.state.selected && !root.state.identityIssue
                        emphasis: true
                        enabled: root.state.canCheck
                        onClicked: root.bridge.check("connection")
                    }
                    Action {
                        text: "Manage device"
                        visible: !!root.state.selected
                        enabled: !!root.state.selected
                        onClicked: root.shell.selectedPage = "Overview"
                    }
                    Action {
                        text: "Open website"
                        visible: !!root.state.configuredWebsite
                        enabled: root.state.canCheck
                        onClicked: root.bridge.openConfiguredWebsite()
                    }
                    Action {
                        objectName: "renameDevice"
                        text: "Rename"
                        visible: !!root.state.selected
                        enabled: root.state.canCheck
                        onClicked: {
                            rename.device = root.state.selected
                            label.text = root.state.selectedLabel
                            rename.error = ""
                            rename.open()
                        }
                    }
                    Action { visible: root.state.identityIssue; text: "Retry with saved identity"; enabled: root.state.canCheck; onClicked: root.bridge.check("connection") }
                    Action { text: "Cancel check"; visible: root.state.canCancel; onClicked: root.bridge.cancel() }
                }
                Ui.Details {
                    theme: root.theme
                    objectName: "deviceConnectionDetails"
                    title: "Advanced connection settings"
                    Layout.fillWidth: true
                    Copy { text: root.state.details; color: root.theme.muted; Layout.fillWidth: true }
                    Ui.LabeledSelect {
                        theme: root.theme
                        controlName: "deviceRouteChoice"
                        caption: "Connection route"
                        Layout.fillWidth: true
                        Layout.maximumWidth: 340
                        model: root.state.privateOnly ? ["automatic", "tailscale"] : ["automatic", "local", "tailscale"]
                        currentIndex: model.indexOf(root.state.mode)
                        onChosen: index => root.bridge.setRoute(model[index])
                    }
                    Ui.LabeledSelect {
                        theme: root.theme
                        controlName: "deviceAuthChoice"
                        caption: "SSH sign-in"
                        Layout.fillWidth: true
                        Layout.maximumWidth: 340
                        model: root.state.authChoices
                        currentIndex: model.indexOf(root.state.authentication)
                        onChosen: index => root.bridge.setAuthentication(model[index])
                    }
                    Copy { text: "Private Tailscale address"; Layout.fillWidth: true }
                    Ui.Input {
                        id: privateAddress
                        theme: root.theme
                        objectName: "privateAddress"
                        Layout.fillWidth: true
                        Layout.maximumWidth: 340
                        text: root.state.privateAddress
                        enabled: root.state.canCheck
                        maximumLength: 256
                        Accessible.name: "Optional private Tailscale address"
                    }
                    Flow {
                        Layout.fillWidth: true
                        spacing: 8
                        Action { objectName: "savePrivateAddress"; text: "Save private address"; enabled: root.state.canCheck; onClicked: root.bridge.savePrivateAddress(privateAddress.text) }
                        Action { objectName: "testCompatibility"; text: "Check compatibility"; enabled: root.state.canCheck; onClicked: root.bridge.check("compatibility") }
                        Action { text: "Read status"; enabled: root.state.canCheck; onClicked: root.bridge.check("monitoring") }
                    }
                    Copy { objectName: "deviceResult"; text: root.state.result; Layout.fillWidth: true }
                }
            }
        }
    }

    Ui.Dialog {
        id: identity
        theme: root.theme
        objectName: "deviceIdentityGuide"
        parent: Overlay.overlay
        anchors.centerIn: parent
        modal: true
        width: Math.min(560, parent.width - 40)
        title: "Verify your CloudStick"
        standardButtons: Dialog.Close
        contentItem: ColumnLayout {
            spacing: 10
            Copy { Layout.fillWidth: true; text: "1. Confirm the Pi’s address from its own screen or with the person who set it up." }
            Copy { Layout.fillWidth: true; text: "2. Ask for the SSH host fingerprint from that trusted source. Use the Pi’s local console if you manage it yourself." }
            Copy { Layout.fillWidth: true; text: "3. Compare it with Manager’s saved fingerprint below. If they differ, stop and ask your administrator to review the change." }
            Ui.Details {
                theme: root.theme
                Layout.fillWidth: true
                title: "Saved identity and console command"
                Copy { Layout.fillWidth: true; text: root.state.details }
                Copy { Layout.fillWidth: true; text: "On the Pi: ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub"; font.family: "monospace" }
            }
            Copy { Layout.fillWidth: true; text: "Your saved key stays in place. Retry the connection after you confirm the address and saved fingerprint."; color: root.theme.muted }
        }
    }

    Ui.Dialog {
        id: rename
        theme: root.theme
        objectName: "renameDeviceDialog"
        parent: Overlay.overlay
        anchors.centerIn: parent
        modal: true
        width: Math.min(440, parent.width - 40)
        property string device
        property string error
        title: "Rename display label"
        onOpened: label.forceActiveFocus()
        contentItem: ColumnLayout {
            spacing: 10
            Ui.Input { id: label; theme: root.theme; objectName: "newDeviceLabel"; Layout.fillWidth: true; maximumLength: 64; Accessible.name: "Device display name" }
            Copy { text: rename.error; visible: !!text; color: root.theme.danger; Layout.fillWidth: true }
        }
        footer: RowLayout {
            Item { Layout.fillWidth: true }
            Action { text: "Cancel"; onClicked: rename.close() }
            Action {
                objectName: "saveDeviceLabel"
                text: "Save name"
                emphasis: true
                enabled: label.text.trim().length > 0
                onClicked: {
                    if (root.bridge.renameSelectedDevice(rename.device, label.text)) rename.close()
                    else rename.error = "Use a unique name and keep this device selected."
                }
            }
        }
    }
}
