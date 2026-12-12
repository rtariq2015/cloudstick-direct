import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "ui" as Ui

ColumnLayout {
    id: root
    required property var shell
    required property var bridge
    required property var reportDialog
    readonly property var theme: shell.designTheme
    readonly property var state: bridge.state
    readonly property var failed: state.diagnosticRows.filter(row => row.state === "failed")
    readonly property var passed: state.diagnosticRows.filter(row => row.state === "healthy")
    readonly property var unchecked: state.diagnosticRows.filter(row => row.state !== "healthy" && row.state !== "failed")
    spacing: 16

    function previewReport() {
        reportDialog.preview = bridge.previewDiagnostics()
        reportDialog.showJson = false
        reportDialog.feedback = ""
        reportDialog.open()
    }

    component Copy: Ui.Body { theme: root.theme }
    component Action: Ui.Button { theme: root.theme }
    component CheckRow: ColumnLayout {
        required property var result
        Layout.fillWidth: true
        spacing: 3
        Copy { text: result.title; font.weight: Font.DemiBold; Layout.fillWidth: true }
        Copy { text: result.detail; color: root.theme.muted; Layout.fillWidth: true }
    }

    Ui.Card {
        theme: root.theme
        Layout.fillWidth: true
        Layout.maximumWidth: 800
        implicitHeight: summary.implicitHeight + 40
        ColumnLayout {
            id: summary
            anchors.fill: parent
            anchors.margins: 20
            spacing: 12

            Ui.LabeledSelect {
                theme: root.theme
                caption: "Device"
                Layout.fillWidth: true
                Layout.maximumWidth: 360
                model: root.state.rows.map(row => row.label)
                currentIndex: root.state.names.indexOf(root.state.selected)
                onChosen: index => root.bridge.selectDevice(root.state.names[index])
            }
            Copy {
                objectName: "diagnosticSummary"
                Layout.fillWidth: true
                font.pixelSize: root.theme.sectionSize
                font.weight: Font.DemiBold
                text: root.state.busy ? "Checking this CloudStick…" :
                      !root.state.diagnosticReceipt ? "Check your CloudStick" :
                      root.failed.length ? root.failed.length + (root.failed.length === 1 ? " check needs attention" : " checks need attention") :
                      root.passed.length ? "All available checks passed" : "No check could be verified"
            }
            Copy {
                text: root.state.diagnosticReceipt ? "Snapshot received " + root.state.diagnosticReceipt :
                      root.state.selected ? "Check website access, USB storage and backup readiness." : "Choose a device to begin."
                color: root.theme.muted
                Layout.fillWidth: true
            }
            Copy {
                visible: !root.state.busy && !root.state.diagnosticReceipt && !!root.state.deviceCheck
                text: root.state.status
                color: root.theme.danger
                Layout.fillWidth: true
            }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Action { objectName: "pageReadStatus"; text: "Run diagnostics"; emphasis: true; enabled: root.state.canCheck; onClicked: root.bridge.check("diagnostics") }
                Action { text: "Cancel check"; visible: root.state.canCancel; onClicked: root.bridge.cancel() }
                Action { text: "Review device connection"; visible: !root.state.selected || root.state.identityIssue; onClicked: root.shell.selectedPage = "Devices" }
                Action { objectName: "exportDiagnostics"; text: "Preview support report"; visible: !!root.state.diagnosticReceipt; enabled: root.state.canExportDiagnostics && !root.shell.updateBlocked; onClicked: root.previewReport() }
                BusyIndicator { visible: root.state.busy; running: visible; width: 30; height: 30 }
            }
        }
    }

    Ui.Card {
        theme: root.theme
        Layout.fillWidth: true
        Layout.maximumWidth: 800
        visible: !!root.state.diagnosticReceipt
        implicitHeight: body.implicitHeight + 40
        ColumnLayout {
            id: body
            anchors.fill: parent
            anchors.margins: 20
            spacing: 13
            Copy {
                text: "Needs attention"
                visible: root.failed.length > 0
                font.weight: Font.DemiBold
                color: root.theme.danger
            }
            Repeater {
                model: root.failed
                delegate: CheckRow {
                    required property var modelData
                    result: modelData
                    Action {
                        objectName: "diagnosticReviewTailscale"
                        visible: (modelData.action || "") === "tailscale-signin"
                        enabled: root.shell.canOpenAccountTools && root.state.canCheck
                        text: root.shell.canOpenAccountTools ? "Review Tailscale sign-in" : "Tailscale setup unavailable"
                        onClicked: root.shell.openAccountSetup("tailscale")
                    }
                }
            }
            Copy {
                objectName: "installationStatusTitle"
                text: root.state.installationStage.title
                font.pixelSize: root.theme.sectionSize
                font.weight: Font.DemiBold
                Layout.fillWidth: true
            }
            Copy { text: root.state.installationStage.detail; Layout.fillWidth: true; color: root.theme.muted }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Action { objectName: "continueVerifiedSetup"; text: "Continue to account setup"; visible: root.state.installationStage.canContinue; enabled: root.state.canCheck; onClicked: root.shell.openAccountSetup() }
                Action { text: "Open configured website"; visible: !!root.state.configuredWebsite; enabled: root.state.canCheck; onClicked: root.bridge.openConfiguredWebsite() }
            }
            Ui.Details {
                theme: root.theme
                title: root.passed.length + " passed checks"
                Layout.fillWidth: true
                visible: root.passed.length > 0
                Repeater { model: root.passed; delegate: CheckRow { required property var modelData; result: modelData } }
            }
            Ui.Details {
                theme: root.theme
                title: root.unchecked.length + " unavailable or untested checks"
                Layout.fillWidth: true
                visible: root.unchecked.length > 0
                Repeater {
                    model: root.unchecked
                    delegate: CheckRow {
                        required property var modelData
                        result: ({title: modelData.title + (modelData.state === "not-tested" ? " · Not tested" : " · Unavailable"), detail: modelData.detail})
                    }
                }
            }
            Ui.Details {
                theme: root.theme
                title: "Device details"
                Layout.fillWidth: true
                Copy { Layout.fillWidth: true; text: "Pi software · " + (root.state.diagnosticVersion || "Unavailable") }
                Copy { visible: !!root.state.configuredWebsite; Layout.fillWidth: true; text: "Configured website · " + root.state.configuredWebsite }
                Action { text: "Open Overview"; onClicked: root.shell.selectedPage = "Overview" }
            }
        }
    }
}
