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
    readonly property var service: state.data.services.find(row => row.label === "Filen backup service")
    spacing: 16

    component Copy: Ui.Body { theme: root.theme }
    component Action: Ui.Button { theme: root.theme }

    Ui.Card {
        theme: root.theme
        Layout.fillWidth: true
        Layout.maximumWidth: 760
        implicitHeight: status.implicitHeight + 40
        ColumnLayout {
            id: status
            anchors.fill: parent
            anchors.margins: 20
            spacing: 12
            RowLayout {
                Layout.fillWidth: true
                Rectangle {
                    implicitWidth: 44; implicitHeight: 44; radius: 10; color: root.theme.tint
                    Ui.Icon { kind: "Backup"; dark: root.shell.dark; anchors.centerIn: parent }
                }
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 2
                    Copy { text: "Filen backup"; font.pixelSize: root.theme.sectionSize; font.weight: Font.DemiBold }
                    Copy { text: "Automatic backup of your virtual USB drive"; color: root.theme.muted; Layout.fillWidth: true }
                }
            }
            Ui.LabeledSelect {
                theme: root.theme
                caption: "Device"
                Layout.fillWidth: true
                Layout.maximumWidth: 350
                model: root.state.rows.map(row => row.label)
                currentIndex: root.state.names.indexOf(root.state.selected)
                onChosen: index => root.bridge.selectDevice(root.state.names[index])
            }
            GridLayout {
                Layout.fillWidth: true
                columns: 2
                columnSpacing: 16
                rowSpacing: 7
                Copy { text: "Backup service" }
                Copy { Layout.fillWidth: true; text: root.state.hasReport && root.service ? root.service.health + " · last check" : "Check pending"; color: root.theme.muted }
                Copy { text: "Account and folder" }
                Copy { Layout.fillWidth: true; text: "Confirm in backup setup"; color: root.theme.muted }
                Copy { text: "Backup transfer" }
                Copy { Layout.fillWidth: true; text: "A downloaded test file is needed to verify backup."; color: root.theme.muted }
            }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Action { objectName: "backupAccountSetup"; text: "Set up backup"; emphasis: true; enabled: root.shell.canOpenAccountTools; onClicked: root.shell.openAccountSetup() }
                Action { text: "Check backup service"; enabled: root.state.canCheck; onClicked: root.bridge.check("monitoring") }
                Action { text: "Add or select a device"; visible: !root.state.selected; onClicked: root.shell.selectedPage = "Devices" }
            }
            Copy { visible: root.state.busy || !!root.state.deviceCheck; text: root.state.busy ? "Checking backup service…" : root.state.status; color: root.theme.muted; Layout.fillWidth: true }
        }
    }
    Ui.Details {
        theme: root.theme
        title: "How to verify a backup"
        Layout.fillWidth: true
        Layout.maximumWidth: 760
        Copy { Layout.fillWidth: true; text: "After enabling backup, save a small test file to the virtual USB drive. Check the chosen folder in Filen and compare the downloaded file with your original." }
        Copy { Layout.fillWidth: true; text: "Backup runs independently of the CloudStick website."; color: root.theme.muted }
    }
}
