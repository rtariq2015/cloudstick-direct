import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "ui" as Ui

ColumnLayout {
    id: root
    required property var shell
    signal returnHome()
    readonly property var theme: shell.designTheme
    readonly property var device: manager.state
    readonly property var progress: checklist.state
    readonly property var account: accounts.state
    readonly property string step: shell.journey
    readonly property bool free: !device.busy && !account.busy && !account.writing && !shell.updateBlocked
    readonly property bool safe: free && !!device.selected && !device.identityIssue
    readonly property bool checked: !!device.diagnosticReceipt && progress.installed && !progress.recovery
    readonly property var stages: ["find", "check", "remote", "public", "filen", "test", "finish"]
    readonly property int index: Math.max(0, stages.indexOf(step))
    readonly property string site: account.website ? account.origin : device.configuredWebsite
    readonly property var titles: ["Start your Raspberry Pi", "Check your CloudStick", "Access from my devices",
                                   "Public website access", "Back up to Filen", "Check your backup", "How to open your CloudStick"]
    spacing: theme.gap
    component Copy: Ui.Body { theme: root.theme; Layout.fillWidth: true; wrapMode: Text.Wrap }
    component Action: Ui.Button { theme: root.theme; enabled: root.safe }
    Ui.StepProgress { visible: !root.shell.linksOnly; theme: root.theme; current: root.index + 1; count: 8 }
    Ui.PageHeader {
        theme: root.theme
        title: root.titles[root.index]
        subtitle: root.shell.linksOnly ? root.device.selectedLabel : "Step " + (root.index + 2) + " of 8" + (root.step === "find" ? " · Pair the Pi you just started" : " · " + root.device.selectedLabel)
    }
    Copy {
        visible: root.progress.saveFailed
        text: "Manager could not save progress. Check the free space on this computer."
    }
    Copy {
        visible: root.device.identityIssue && root.step !== "find"
        text: "The device identity changed. Stop here and review the saved CloudStick in Devices."
    }
    component PortGuide: Rectangle {
        id: port
        property string label
        property string actionText
        property bool plugged: false
        Layout.fillWidth: true
        implicitHeight: 124
        radius: root.theme.cardRadius
        color: root.theme.surface
        border.color: root.theme.line
        Column {
            anchors.centerIn: parent
            spacing: 5
            Copy { anchors.horizontalCenter: parent.horizontalCenter; text: port.label; font.bold: true }
            Item {
                width: 98; height: 44; anchors.horizontalCenter: parent.horizontalCenter
                Rectangle {
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: 72; height: 25; radius: 5; color: root.theme.muted
                    Rectangle {
                        anchors.centerIn: parent; width: 62; height: 15; radius: 3; color: root.theme.surface
                        Rectangle { x: 8; y: 3; width: 46; height: 5; radius: 2; color: root.theme.muted }
                    }
                }
                Rectangle {
                    visible: port.plugged
                    anchors.horizontalCenter: parent.horizontalCenter
                    y: 14; width: 50; height: 20; radius: 4; color: root.theme.accent
                    Rectangle { anchors.horizontalCenter: parent.horizontalCenter; y: 18; width: 12; height: 12; color: root.theme.accent }
                }
            }
            Copy { anchors.horizontalCenter: parent.horizontalCenter; text: port.actionText; color: port.plugged ? root.theme.accent : root.theme.ink }
        }
    }
    ColumnLayout {
        visible: root.step === "find"
        Layout.fillWidth: true
        spacing: 12
        Copy { text: "1. With the Pi powered off, insert the safely ejected card. If your CloudStick is already running, leave the card in place." }
        Copy { text: "2. Connect power to PWR IN. Leave the USB data port empty. Wait for the Pi to start on the same home network as this computer." }
        RowLayout {
            Layout.fillWidth: true
            PortGuide { label: "USB"; actionText: "Leave empty" }
            PortGuide { label: "PWR IN"; actionText: "Connect power"; plugged: true }
        }
        Copy { text: "3. Find your CloudStick. If it is missing, check that both devices are on the same network and guest Wi-Fi is off." }
        Action {
            objectName: "findPreparedDevice"
            text: "Find my CloudStick"
            enabled: root.free
            emphasis: true
            onClicked: manager.findForSetup()
        }
        Action {
            visible: root.progress.sameCard
            text: "Check saved CloudStick"
            onClicked: root.shell.showStep("check")
        }
    }
    ColumnLayout {
        visible: root.step === "check"
        Layout.fillWidth: true
        spacing: 10
        Copy { text: root.device.busy ? "Checking startup and storage…" :
                     root.device.diagnosticReceipt ? root.device.installationStage.title + " · " + root.device.installationStage.detail :
                     "Check that the Pi has finished starting. If asked, use the Pi password you chose in Raspberry Pi Imager." }
        Copy { visible: !root.device.busy && !root.checked; text: root.device.status; color: root.shell.muted }
        Copy { visible: root.checked; text: (root.progress.usb ? "USB storage detected." : "USB storage needs a check.") +
                    (root.progress.health ? "" : " The administration check is unresolved.") }
        Action { visible: !root.checked || !root.progress.health || !root.progress.usb; objectName: "journeyCheck"; text: "Check installation"; emphasis: !root.checked; onClicked: manager.check("diagnostics") }
        Action { visible: root.device.canCancel; enabled: true; text: "Cancel check"; onClicked: manager.cancel() }
        ConnectionStatus { compact: true; visible: root.checked; shell: root.shell; Layout.fillWidth: true }
        Action {
            visible: root.checked
            objectName: "journeyContinue"
            emphasis: true
            text: "Continue setup"
            onClicked: root.shell.showStep(["public","filen","test"].includes(root.progress.step) ? root.progress.step : "remote")
        }
    }
    ColumnLayout {
        Layout.fillWidth: true
        visible: ["remote", "public", "filen"].includes(root.step) && !root.account.busy
        spacing: 10
        Copy {
            text: root.step === "remote" ? "Use Tailscale to reach your CloudStick privately from your own devices. " + root.account.local :
                  root.step === "public" ? "Optional. Anyone with the link can reach the website password screen. You can keep this private and continue." :
                  "Choose a Filen folder and review automatic backup before turning it on."
        }
        Copy {
            visible: (root.step === "remote" && root.progress.remote === "connected") ||
                     (root.step === "filen" && root.progress.backup === "enabled")
            text: root.step === "remote" ? "Tailscale was connected at the last check." : "Automatic backup was enabled at the last check."
            font.bold: true
        }
        Copy { text: "Keep power connected. Safely eject the USB drive and unplug the USB data cable before setup."; color: root.shell.muted }
        Action {
            objectName: "journeyAccount"
            emphasis: (root.step === "filen" && root.progress.backup !== "enabled") ||
                      (root.step === "remote" && root.progress.remote !== "connected")
            text: root.step === "remote" ? "Check or connect Tailscale" : root.step === "public" ? "Review website access" : "Check or set up Filen"
            onClicked: root.shell.openAccountSetup(root.step === "remote" ? "tailscale" : root.step)
        }
        Action {
            objectName: "journeyNext"
            emphasis: root.step === "public" || (root.step === "filen" && root.progress.backup === "enabled") ||
                      (root.step === "remote" && root.progress.remote === "connected")
            text: root.step === "filen" ? (root.progress.backup === "enabled" ? "Check a USB backup" : "Skip for now") :
                  root.step === "remote" && root.progress.remote !== "connected" ? "Skip private access" :
                  root.step === "public" && !root.site ? "Skip public access" : "Continue"
            onClicked: {
                if (root.step === "remote") {
                    if (!root.progress.remote) checklist.skip("remote")
                    root.shell.showStep("public")
                } else if (root.step === "public") root.shell.showStep("filen")
                else {
                    if (!root.progress.backup) checklist.skip("backup")
                    root.shell.showStep(root.progress.backup === "enabled" ? "test" : "finish")
                }
            }
        }
    }
    ColumnLayout {
        visible: root.step === "test" && !root.account.busy
        Layout.fillWidth: true
        Copy {
            visible: root.account.hasSample
            text: "Your existing sample is selected. You can check it without writing another file."
        }
        Copy {
            visible: !!root.device.diagnosticReceipt
            text: (root.progress.usb ? "Read-only USB storage detected" : "USB storage not confirmed") + " · " + root.device.diagnosticReceipt
        }
        Action { text: "Check USB storage"; onClicked: manager.check("diagnostics") }
        Action { text: root.progress.sample ? "See results" : "See results with test pending"; onClicked: root.shell.showStep("finish") }
    }
    ColumnLayout {
        Layout.fillWidth: true
        visible: root.step === "finish"
        spacing: 10
        Copy {
            visible: !root.shell.linksOnly
            text: root.progress.ready ? "Selected setup checks passed · " + root.progress.checked :
                  root.checked ? "Local installation detected. Some checks still need attention." : "Check installation to confirm startup and storage."
            color: root.shell.muted
        }
        Copy { text: "On this computer"; font.bold: true }
        Copy { text: "Open USB files in Manager. The website runs inside your Pi and does not provide a direct home Wi-Fi link." }
        Action { objectName: "summaryFiles"; emphasis: true; text: "Open USB files"; onClicked: root.shell.openSelectedFiles() }
        Copy { text: "Away from home · Tailscale"; font.bold: true }
        Copy { visible: !root.device.privateWebsite; text: root.device.privateAddress ? "A private route is saved. A separate private website link has not been verified." : "No private website link verified. Use Tailscale for private device access." }
        Copy { visible: !!root.device.privateWebsite; text: root.device.privateWebsite + " · Private website configured. Access from this computer is untested." }
        Flow {
            visible: !!root.device.privateWebsite
            Layout.fillWidth: true
            spacing: 8
            Action { text: "Open private website"; onClicked: manager.useWebsite(true, false) }
            Action { text: "Copy private link"; onClicked: manager.useWebsite(true, true) }
        }
        Action { text: "Review private access"; onClicked: root.shell.showStep("remote") }
        Copy { text: "Public website"; font.bold: true }
        Copy { objectName: "summaryWebsite"; text: root.site ? root.site + (root.account.website ? " · Password screen checked" : " · Configured address, outside access untested") :
               root.device.diagnosticReceipt ? "No public link confirmed. Public access is optional." : "Check website settings to look for an existing link." }
        Copy { visible: !!root.site; text: "Use the website password chosen during setup. Anyone with this link can reach the sign-in screen." }
        Flow {
            Layout.fillWidth: true
            spacing: 8
            Action { visible: !!root.site; text: "Open website"; onClicked: root.account.website ? accounts.websiteAction(false) : manager.openConfiguredWebsite() }
            Action { visible: !!root.site; text: "Copy link"; onClicked: root.account.website ? accounts.websiteAction(true) : manager.copyConfiguredWebsite() }
            Action { text: "Check website settings"; onClicked: manager.check("diagnostics") }
            Action { text: "Review public access"; onClicked: root.shell.showStep("public") }
        }
        Copy {
            text: root.device.busy ? "Checking website settings…" : root.device.status
            visible: root.device.busy || root.device.status === "Website link copied." || root.device.status.indexOf("Could not open") === 0
        }
        Copy { text: "Cloud backup"; font.bold: true }
        Copy { text: (root.account.destination ? "Filen folder · " + root.account.destination.slice(1).split("/").join(" › ") + "\n" : "") +
                     "Last backup setting · " + (root.progress.backup || "Unknown") + "\nLast verified USB sample · " + (root.account.verified || "No saved result") }
        Action { text: "Review backup"; onClicked: root.shell.showStep("filen") }
        Action { text: "Done"; emphasis: true; enabled: root.free; onClicked: { if (!root.shell.linksOnly && root.progress.ready) checklist.saveStep(""); root.returnHome() } }
    }
    Copy {
        visible: !root.free && root.device.busy && root.step === "test"
        text: "Checking the protected USB storage…"
    }
    Flow {
        Layout.fillWidth: true
        spacing: 8
        visible: root.free && root.step !== "finish"
        Action { visible: root.index > 1; text: "Back"; onClicked: root.shell.showStep(root.stages[root.index - 1]) }
        Action { text: "Save and exit"; enabled: root.free; onClicked: root.returnHome() }
    }
}
