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
    readonly property bool canConfigure: shell.canOpenAccountTools && state.canCheck
    spacing: theme.gap

    component Copy: Ui.Body { theme: root.theme }
    component Action: Ui.Button { theme: root.theme }

    Ui.PageHeader { theme: root.theme; title: "Cloud backup"; subtitle: "Back up files from the virtual USB drive to Filen." }

    Ui.Card {
        theme: root.theme
        Layout.fillWidth: true
        Layout.maximumWidth: 960
        implicitHeight: status.implicitHeight + 2 * theme.cardPadding
        ColumnLayout {
            id: status
            anchors.fill: parent
            anchors.margins: root.theme.cardPadding
            spacing: 12
            RowLayout {
                Layout.fillWidth: true
                spacing: 12
                Ui.IconBadge { theme: root.theme; kind: "Backup" }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    Copy { text: "Filen"; font.pixelSize: root.theme.sectionSize; font.weight: Font.DemiBold; Layout.fillWidth: true }
                    Copy { text: root.state.selectedLabel || "Select a CloudStick"; color: root.theme.muted; Layout.fillWidth: true }
                }
                Action {
                    objectName: "backupAccountSetup"
                    text: "Account setup"
                    visible: root.width >= 610
                    enabled: root.shell.canOpenAccountTools
                    onClicked: root.shell.openAccountSetup()
                }
            }
            GridLayout {
                Layout.fillWidth: true
                columns: root.width >= 580 ? 3 : 2
                columnSpacing: 8
                rowSpacing: 8
                Ui.FeatureStatusTile {
                    theme: root.theme
                    title: "Backup service"
                    kind: "Services"
                    statusText: root.state.hasReport && root.service ? root.service.health + " · last check" : "Check pending"
                    active: root.state.hasReport && root.service?.state === "active"
                }
                Ui.FeatureStatusTile {
                    theme: root.theme
                    title: "Account and folder"
                    kind: "Files"
                    statusText: "Review in account setup"
                }
                Ui.FeatureStatusTile {
                    theme: root.theme
                    title: "Last verified transfer"
                    kind: "Diagnostics"
                    statusText: "Unverified"
                }
            }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Action { text: "Connect Filen"; emphasis: true; enabled: root.canConfigure; onClicked: root.shell.openAccountSetup("filen") }
                Action { text: "Check backup status"; enabled: root.state.canCheck; onClicked: root.bridge.check("monitoring") }
                Action { text: "Choose a device"; visible: !root.state.selected; onClicked: root.shell.selectedPage = "Devices" }
                Action { text: "Cancel check"; visible: root.state.canCancel; onClicked: root.bridge.cancel() }
            }
            Copy {
                visible: root.state.busy || root.state.identityIssue || !!root.state.deviceCheck && !root.state.hasReport
                text: root.state.busy ? "Checking backup service…" : root.state.status
                color: root.theme.muted
                Layout.fillWidth: true
            }
        }
    }

    ColumnLayout {
        Layout.fillWidth: true
        Layout.maximumWidth: 960
        spacing: 8
        Ui.SettingsRow {
            theme: root.theme; kind: "Files"; title: "Private backup folder"
            description: "Review or create the destination chosen during installation."
            Action { text: "Review folder"; enabled: root.canConfigure; onClicked: root.shell.openAccountSetup("folder") }
        }
        Ui.SettingsRow {
            theme: root.theme; kind: "Backup"; title: "Automatic backup"
            description: "Uploads require separate approval."
            Action { text: "Review activation"; enabled: root.canConfigure; onClicked: root.shell.openAccountSetup("filen", true) }
        }
    }

    Ui.Details {
        theme: root.theme
        title: "How to verify a backup"
        Layout.fillWidth: true
        Layout.maximumWidth: 760
        Copy { Layout.fillWidth: true; text: "After enabling backup, save a small test file to the virtual USB drive. Check the chosen folder in Filen and compare the downloaded file with your original." }
        Copy { Layout.fillWidth: true; text: "Backup runs independently of the CloudStick website." ; color: root.theme.muted }
    }
}
