import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "ui" as Ui

ColumnLayout {
    id: panel
    property var theme
    property bool installation: false
    Layout.fillWidth: true
    spacing: 14
    Ui.Body { theme: panel.theme; text: "CloudStick release"; font.pixelSize: 20; font.weight: Font.DemiBold; Layout.fillWidth: true }
    Ui.Body { theme: panel.theme; Layout.fillWidth: true; text: "One release selects the compatible Manager, Pi core and account tools. Exact component versions are in Advanced details." }
    Ui.Body { theme: panel.theme; Layout.fillWidth: true; text: "Installed CloudStick: " + updates.state.installedProductVersion + "\nAvailable CloudStick: " + updates.state.availableVersion }
    Ui.Body { theme: panel.theme; Layout.fillWidth: true; text: "Compatibility: " + updates.state.compatibility; color: panel.theme.muted }
    Ui.Body { theme: panel.theme; Layout.fillWidth: true; text: updates.state.runtimeStatus; color: panel.theme.muted }
    Ui.Select { theme: panel.theme; objectName: "productChannel"; Layout.fillWidth: true
        model: ["Stable releases", "Preview releases"]
        currentIndex: updates.state.channel === "preview" ? 1 : 0
        enabled: !updates.state.busy && !updates.state.installing && !updates.state.recovery
        Accessible.name: "CloudStick release channel"
        onActivated: updates.setChannel(currentIndex === 1 ? "preview" : "stable")
    }
    Flow { Layout.fillWidth: true; spacing: 10
        Ui.Button { theme: panel.theme; objectName: "checkProductRelease"; text: "Check for CloudStick releases"; emphasis: true; enabled: updates.state.canCheck; onClicked: updates.check() }
        Ui.Button { theme: panel.theme; objectName: "downloadProductRelease"; text: "Download and verify"; enabled: updates.state.canDownload; onClicked: updates.download() }
        Ui.Button { theme: panel.theme; objectName: "useProductRelease"; text: "Use for SD card installation"; visible: panel.installation; enabled: updates.state.canUse; onClicked: updates.useForInstallation() }
        Ui.Button { theme: panel.theme; objectName: "approveLaptopUpdate"; text: "Update this laptop and restart"; visible: !panel.installation; enabled: updates.state.canInstall; onClicked: { approval.identity = updates.state.approvalIdentity; approval.version = updates.state.availableVersion; approval.open() } }
        Ui.Button { theme: panel.theme; text: "Verify update and restart"; visible: updates.state.installing && !updates.state.busy; onClicked: updates.verifyAndRestart() }
        Ui.Button { theme: panel.theme; text: "Review interrupted laptop update"; visible: updates.state.recovery && !updates.state.installing; enabled: !updates.state.busy; onClicked: updates.reviewRecovery() }
        Ui.Button { theme: panel.theme; text: "Open recovery folder"; visible: updates.state.recovery && !updates.state.installing; enabled: !updates.state.busy; onClicked: updates.openRecoveryFolder() }
    }
    BusyIndicator { running: updates.state.busy; visible: running }
    Ui.Message { theme: panel.theme; Layout.fillWidth: true; text: updates.state.message }
    Ui.Body { theme: panel.theme; Layout.fillWidth: true; color: panel.theme.muted; text: "Downloads are checked against GitHub SHA-256 metadata. This is not independent publisher authentication. Nothing installs without your explicit approval and the system's administrator prompt. Connected Pis are never updated or restarted here." }
    Ui.Toggle { theme: panel.theme; objectName: "automaticProductChecks"; visible: !panel.installation; text: "Check for releases automatically while Manager is open"; checked: updates.state.automaticChecks; enabled: !updates.state.installing && !updates.state.recovery; onToggled: updates.setAutomaticChecks(checked) }
    Ui.Toggle { theme: panel.theme; objectName: "automaticProductDownloads"; visible: !panel.installation; text: "Automatically download verified components after checking"; checked: updates.state.automaticDownloads; enabled: !updates.state.installing && !updates.state.recovery; onToggled: updates.setAutomaticDownloads(checked) }
    Ui.Details { theme: panel.theme; title: "Release notes"; Layout.fillWidth: true
        Ui.Body { theme: panel.theme; Layout.fillWidth: true; text: updates.state.releaseNotes || "Check for a release to read its notes."; textFormat: Text.PlainText }
    }
    Ui.Details { theme: panel.theme; title: "Advanced component details"; Layout.fillWidth: true
        Ui.Body { theme: panel.theme; Layout.fillWidth: true; text: updates.state.advanced || "No compatible manifest loaded."; textFormat: Text.PlainText }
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
