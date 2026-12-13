import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Dialogs
import "ui" as Ui

ColumnLayout {
    id: root
    required property var shell
    required property var bridge
    property bool guided: false
    required property var account
    readonly property var check: account.state
    readonly property bool needsRepair: ["failed", "failed-disabled", "stopped"].includes(check.backupState)
    readonly property bool accessible: ["running", "cloud", "sample", "waiting"].includes(check.result)
    Dialogs.FolderDialog {
        id: drive
        property string deviceKey: ""
        title: "Select the CloudStick USB drive to write one sample"
        onAccepted: root.account.createSample(selectedFolder, deviceKey)
    }
    readonly property var theme: shell.designTheme
    readonly property var state: bridge.state
    readonly property var service: state.data.services.find(row => row.label === "Filen backup service")
    // A service snapshot can refresh the running state, never the account or upload result.
    readonly property bool showService: state.hasReport && !!service && (!check.backupState ||
        Date.parse(state.data.last_refreshed.replace(" ", "T").replace(" UTC", "Z")) > Date.parse(check.checked))
    readonly property bool canConfigure: shell.canOpenAccountTools && state.canCheck
    spacing: theme.gap

    component Copy: Ui.Body { theme: root.theme }
    component Action: Ui.Button { theme: root.theme }

    ColumnLayout {
        visible: !root.guided; Layout.fillWidth: true; spacing: root.theme.gap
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
                    objectName: "backupServiceReading"
                    statusText: root.showService ? root.service.health + " · " + root.state.data.last_refreshed :
                                root.needsRepair ? (root.check.backupState === "stopped" ? "Stopped" : "Startup failed") : root.check.backupState === "starting" ? "Starting" : root.check.backupState === "running" ? "Enabled and running" : root.check.backupState === "paused" ? "Paused" : root.check.backupState === "absent" ? "Not enabled" : "Check pending"
                    active: root.showService ? root.service.state === "active" : root.check.backupState === "running"
                }
                Ui.FeatureStatusTile {
                    theme: root.theme
                    title: "Account and folder"
                    kind: "Files"
                    statusText: root.accessible ? "Connected · folder accessible" : root.check.result === "expired" ? "Sign in again" : root.check.result === "new" ? "Not connected" : "Access not confirmed"
                    active: root.accessible
                }
                Ui.FeatureStatusTile {
                    theme: root.theme
                    title: "Last verified USB sample"
                    kind: "Diagnostics"
                    statusText: root.check.verified || "No saved result"
                }
            }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Action { text: root.showService && root.service.state === "active" ? "Review backup" : root.needsRepair ? "Repair backup" : root.check.backupState === "running" ? "Review or pause backup" : root.check.backupState === "paused" ? "Review or resume backup" : "Set up cloud backup"; emphasis: true; enabled: root.canConfigure; onClicked: root.shell.openAccountSetup("filen") }
                Action {
                    text: root.state.diagnosticReceipt ? "See check results" : "Check service"
                    enabled: root.state.canCheck && !root.check.busy
                    onClicked: {
                        if (root.state.diagnosticReceipt) root.shell.selectedPage = "Diagnostics"
                        else root.bridge.check("monitoring")
                    }
                }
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

    Copy { Layout.fillWidth: true; visible: !!root.check.checked; text: root.check.checked + " · " + root.check.message }
    Copy { Layout.fillWidth: true; text: "Last scan, current upload activity and last successful upload are unavailable from this client. A running service does not confirm a transfer." }
    Copy { Layout.fillWidth: true; text: "When enabled, backup watches for changes and scans every five minutes. The schedule is fixed. The website’s device recovery copies are separate from Filen." }
    Copy { Layout.fillWidth: true; text: "Active profiles keep their account and folder to protect backup history. Pause here before seeking help with a change of account or destination." }
    Copy { Layout.fillWidth: true; text: "Cloud access test · Safely eject and disconnect USB data first. Keep power connected. This checks the Filen account and folder without uploading." }
    Action { text: "Check cloud access"; enabled: root.canConfigure && !root.check.busy && !root.check.writing; onClicked: root.shell.openAccountSetup("cloud") }
    }
    Copy { Layout.fillWidth: true; text: "USB backup test"; font.weight: Font.DemiBold; font.pixelSize: root.theme.sectionSize }
    Copy { Layout.fillWidth: true; text: "1. With automatic backup on, connect the designated test CloudStick to this computer using USB data. Choose its drive below. Manager will add one small text file. It may upload to Filen and will remain in both places." }
    Action { visible: !root.guided || !root.check.hasSample; text: root.check.hasSample ? "Write a new test file…" : "Choose USB drive and write sample…"; enabled: !!root.check.testKey && !root.check.busy && !root.check.writing; onClicked: { drive.deviceKey = root.check.testKey; drive.open() } }
    Copy { Layout.fillWidth: true; visible: !!root.check.sampleMessage; text: root.check.sampleMessage; color: root.theme.accent }
    Copy { Layout.fillWidth: true; text: "2. Safely eject and disconnect USB data. Keep power connected. Allow five minutes, then compare the original with the read-only USB source and a new download from Filen." }
    Action { objectName: "verifySample"; text: root.guided ? "Check the same test file" : "Verify USB backup"; enabled: root.canConfigure && root.check.hasSample && !root.check.busy && !root.check.writing; onClicked: root.shell.openAccountSetup("sample") }
    Copy { Layout.fillWidth: true; text: "Backup runs on the CloudStick independently of Manager and the website. Sample checks only verify the tested file." ; color: root.theme.muted }
}
