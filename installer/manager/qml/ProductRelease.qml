import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "ui" as Ui

ColumnLayout {
    id: panel
    property var theme
    readonly property var state: updates.state
    Layout.fillWidth: true
    spacing: 14

    Ui.Card {
        theme: panel.theme
        Layout.fillWidth: true
        implicitHeight: release.implicitHeight + 2 * theme.cardPadding
        ColumnLayout {
            id: release
            anchors.fill: parent
            anchors.margins: panel.theme.cardPadding
            spacing: 12
            RowLayout {
                Layout.fillWidth: true
                spacing: 12
                Ui.IconBadge { theme: panel.theme; kind: "Updates"; size: 48 }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 3
                    Ui.Body {
                        theme: panel.theme
                        Layout.fillWidth: true
                        font.pixelSize: panel.theme.sectionSize
                        font.weight: Font.DemiBold
                        text: panel.state.relaunchPending ? "Restart Manager" : panel.state.recovery ? "Review the last laptop update" :
                              panel.state.busy ? "Checking Manager on this computer…" :
                              panel.state.updateAvailable ? "An update is available" : "Manager on this computer"
                    }
                    Ui.Body { theme: panel.theme; Layout.fillWidth: true; color: panel.theme.muted; text: panel.state.message }
                }
            }
            GridLayout {
                Layout.fillWidth: true
                columns: 2
                columnSpacing: 16
                rowSpacing: 6
                Ui.Body { theme: panel.theme; text: "Installed version" }
                Ui.Body { theme: panel.theme; text: panel.state.installedProductVersion; color: panel.theme.muted; Layout.fillWidth: true }
                Ui.Body { theme: panel.theme; text: "Latest on " + panel.state.channel + " channel" }
                Ui.Body { theme: panel.theme; text: panel.state.availableVersion; color: panel.theme.muted; Layout.fillWidth: true }
            }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Ui.Button {
                    theme: panel.theme
                    objectName: "checkProductRelease"
                    text: panel.state.updateAvailable ? "Check again" : "Check for updates"
                    visible: !panel.state.recovery && !panel.state.installing
                    emphasis: !panel.state.updateAvailable
                    enabled: panel.state.canCheck
                    onClicked: updates.check()
                }
                Ui.Button {
                    theme: panel.theme
                    objectName: "downloadProductRelease"
                    text: "Download update"
                    emphasis: true
                    visible: panel.state.updateAvailable && !panel.state.downloaded && !panel.state.recovery && !panel.state.installing
                    enabled: panel.state.canDownload
                    onClicked: updates.download()
                }
                Ui.Button {
                    theme: panel.theme
                    objectName: "approveLaptopUpdate"
                    text: "Update this laptop…"
                    emphasis: true
                    visible: panel.state.canInstall
                    onClicked: { approval.identity = panel.state.approvalIdentity; approval.version = panel.state.availableVersion; approval.open() }
                }
                Ui.Button { theme: panel.theme; text: "Verify update and restart"; emphasis: true; visible: panel.state.installing && !panel.state.busy; onClicked: updates.verifyAndRestart() }
                Ui.Button { objectName: "retryVerifiedLaunch"; theme: panel.theme; text: "Retry launch"; emphasis: true; visible: panel.state.relaunchPending; onClicked: updates.verifyAndRestart() }
                Ui.Button { theme: panel.theme; text: "Check current update status"; emphasis: true; visible: panel.state.recovery && !panel.state.installing && !panel.state.relaunchPending; enabled: !panel.state.busy; onClicked: updates.reviewRecovery() }
                Ui.Button { theme: panel.theme; text: "Open recovery folder"; visible: panel.state.recovery && !panel.state.installing; onClicked: updates.openRecoveryFolder() }
                BusyIndicator { running: panel.state.busy; visible: running; width: 32; height: 32 }
            }

            Ui.Details {
                theme: panel.theme
                title: "Release notes"
                Layout.fillWidth: true
                visible: !!panel.state.releaseNotes
                Ui.Body { theme: panel.theme; Layout.fillWidth: true; text: panel.state.releaseNotes }
            }
        }
    }

    Ui.SettingsRow {
        theme: panel.theme
        kind: "Devices"
        title: "CloudStick software · " + (manager.state.selectedLabel || "Choose a device")
        description: "In-place updates are unavailable. Use Diagnostics to check this CloudStick. Preparing a new card cannot update an existing installation."
    }

    Ui.Card {
        theme: panel.theme
        Layout.fillWidth: true
        implicitHeight: prefs.implicitHeight + 32
        Ui.Details {
            id: prefs
            anchors.fill: parent
            anchors.margins: 16
            theme: panel.theme
            objectName: "updatePreferences"
            title: "Update preferences"
            Layout.fillWidth: true
            Ui.Select {
                theme: panel.theme
                objectName: "productChannel"
                Layout.fillWidth: true
                Layout.maximumWidth: 340
                model: ["Stable releases", "Preview releases"]
                currentIndex: panel.state.channel === "preview" ? 1 : 0
                enabled: !panel.state.busy && !panel.state.installing && !panel.state.recovery
                Accessible.name: "CloudStick release channel"
                onActivated: updates.setChannel(currentIndex === 1 ? "preview" : "stable")
            }
            Ui.Toggle { theme: panel.theme; objectName: "automaticProductChecks"; text: "Check for updates automatically"; checked: panel.state.automaticChecks; enabled: !panel.state.installing && !panel.state.recovery; onToggled: updates.setAutomaticChecks(checked) }
            Ui.Toggle { theme: panel.theme; objectName: "automaticProductDownloads"; text: "Automatically download verified updates"; checked: panel.state.automaticDownloads; enabled: !panel.state.installing && !panel.state.recovery; onToggled: updates.setAutomaticDownloads(checked) }
        }
    }

    Ui.Dialog { id: approval; theme: panel.theme; property string identity; property string version
        objectName: "laptopUpdateConsent"
        title: "Update this laptop?"
        parent: Overlay.overlay
        width: Math.min(560, parent.width - 32)
        contentWidth: width - leftPadding - rightPadding
        modal: true; anchors.centerIn: parent
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Item { implicitHeight: approvalText.implicitHeight
        Ui.Body { id: approvalText; theme: panel.theme; width: approval.contentWidth
            text: "Install CloudStick " + approval.version + " on this laptop using the system package installer. You will approve administrator access there. Manager verifies and retains the previous package and checks your saved settings before restarting.\n\nThis download uses GitHub checksums, not independently signed publisher metadata. No connected Pi will be changed. If interrupted, stop for recovery review; installation is never automatically retried." }
        }
        onAccepted: updates.requestInstall(identity)
    }
}
