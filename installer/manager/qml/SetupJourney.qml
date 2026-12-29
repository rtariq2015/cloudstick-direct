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
    readonly property bool checked: !!device.diagnosticReceipt && device.installationStage.canContinue && progress.installed && !progress.recovery
    readonly property var stages: ["find", "check", "remote", "public", "filen", "test", "finish"]
    readonly property int index: Math.max(0, stages.indexOf(step))
    readonly property int progressIndex: index >= stages.indexOf("public") ? index - 1 : index
    readonly property string site: account.website ? account.origin : device.configuredWebsite
    readonly property var titles: ["Start your Raspberry Pi", "Check your CloudStick", "Access from my devices",
                                   "Public website access", "Back up to Filen", "Check your backup", "How to open your CloudStick"]
    spacing: theme.gap
    component Copy: Ui.Body { theme: root.theme; Layout.fillWidth: true; wrapMode: Text.Wrap }
    component Action: Ui.Button { theme: root.theme; enabled: root.safe }
    Ui.StepProgress { visible: !root.shell.linksOnly; theme: root.theme; current: root.progressIndex + 1; count: 7 }
    Ui.PageHeader {
        theme: root.theme
        title: root.shell.linksOnly ? "My website links" : root.titles[root.index]
        subtitle: root.shell.linksOnly ? root.device.selectedLabel : "Step " + (root.progressIndex + 2) + " of 7" + (root.step === "find" ? " · Pair the Pi you just started" : " · " + root.device.selectedLabel)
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
        Copy { text: "1. Put the card in your Pi while it is off. If it is already on, leave the card in." }
        Copy { text: "2. Plug in power. Wait for your Pi to start." }
        RowLayout {
            Layout.fillWidth: true
            PortGuide { label: "USB"; actionText: "Leave USB empty" }
            PortGuide { label: "PWR IN"; actionText: "Plug in power"; plugged: true }
        }
        Copy { text: "3. Use the same home Wi-Fi on your Pi and computer. Guest Wi-Fi can hide your Pi." }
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
                     root.device.diagnosticReceipt ? root.checked ? "CloudStick is installed." : root.device.installationStage.title + " · " + root.device.installationStage.detail :
                     "Check that your Pi is ready. Use the Pi password you chose in Raspberry Pi Imager." }
        Copy { visible: !root.device.busy && !root.checked; text: root.device.status; color: root.shell.muted }
        Copy { visible: root.checked; text: (root.progress.usb ? "USB storage is ready." : "USB storage needs a check.") +
                    (root.progress.health ? "" : " One system check still needs attention.") }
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
            text: root.step === "remote" ? "Want access away from home? Sign in to Tailscale in your laptop browser. You can skip this and still back up to Filen. " + root.account.local :
                  root.step === "public" ? "Want to open your website without Tailscale? Anyone with the link can reach the password screen. You can skip this." :
                  "Sign in to Filen, use the suggested empty folder or choose your own, then review before uploads start."
        }
        Copy {
            visible: (root.step === "remote" && root.progress.remote === "connected") ||
                     (root.step === "filen" && root.progress.backup === "enabled")
            text: root.step === "remote" ? "Tailscale was connected at the last check." : "Automatic backup was enabled at the last check."
            font.bold: true
        }
        Copy { text: "Keep power on. Eject the USB drive, then unplug the USB data cable."; color: root.shell.muted }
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
                  root.step === "remote" ? (root.progress.remote === "connected" ? "Continue to Filen" : "Skip Tailscale and go to Filen") :
                  root.step === "public" && !root.site ? "Skip for now" : "Continue"
            onClicked: {
                if (root.step === "remote") {
                    if (!root.progress.remote) checklist.skip("remote")
                    root.shell.showStep("filen")
                } else if (root.step === "public") root.shell.showStep("filen")
                else {
                    if (!root.progress.backup) checklist.skip("backup")
                    root.shell.showStep(root.progress.backup === "enabled" ? "test" : "finish")
                }
            }
        }
        Action {
            objectName: "journeyOptionalPublic"
            visible: root.step === "remote"
            text: "Review public website access (optional)"
            onClicked: {
                if (!root.progress.remote) checklist.skip("remote")
                root.shell.showStep("public")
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
                  root.checked ? "CloudStick is installed. Some checks are still open." : "Check installation to confirm startup and storage."
            color: root.shell.muted
        }
        Copy { text: "On this computer"; font.pixelSize: root.theme.sectionSize; font.bold: true }
        Copy {
            text: root.device.localAddress ? "This link works here for up to an hour. It closes when you switch devices or quit Manager." :
                  "This button does not turn on public access.\nIf Manager asks, use your Pi password. In the browser, use your website password."
        }
        Copy {
            objectName: "localSiteMessage"
            visible: !!root.device.localMessage
            text: root.device.localMessage
            color: root.shell.muted
        }
        Copy { visible: !!root.device.localAddress; text: root.device.localAddress; font.bold: true }
        Flow {
            Layout.fillWidth: true
            spacing: 10
            Action {
                objectName: "openLocalWebsite"
                emphasis: true
                text: "Open website"
                visible: !root.device.localStarting
                onClicked: manager.useLocalSite(false)
            }
            Action {
                objectName: "copyLocalWebsite"
                visible: !!root.device.localAddress
                text: "Copy link"
                onClicked: manager.useLocalSite(true)
            }
            Action {
                objectName: "stopLocalWebsite"
                enabled: true
                visible: root.device.localStarting || !!root.device.localAddress
                text: root.device.localStarting ? "Cancel" : "Close link"
                onClicked: manager.closeLocalSite()
            }
            Action { objectName: "summaryFiles"; text: "Open USB files"; onClicked: root.shell.openSelectedFiles() }
        }
        Copy { text: "On my other devices"; font.pixelSize: root.theme.sectionSize; font.bold: true }
        Copy {
            text: root.device.privateWebsite ? root.device.privateWebsite + "\nSign in to Tailscale on the other device." :
                  "Use Tailscale to open the site on your own devices."
        }
        Flow {
            Layout.fillWidth: true
            spacing: 10
            Action { visible: !!root.device.privateWebsite; text: "Open private website"; onClicked: manager.useWebsite(true, false) }
            Action { visible: !!root.device.privateWebsite; text: "Copy private link"; onClicked: manager.useWebsite(true, true) }
            Action { text: "Private access"; onClicked: root.shell.showStep("remote") }
        }
        Copy { text: "Public website"; font.pixelSize: root.theme.sectionSize; font.bold: true }
        Copy {
            objectName: "summaryWebsite"
            text: root.site ? root.site + "\nAnyone with this link can reach the password screen. Access from outside still needs a test." :
                  root.device.diagnosticReceipt ? "No public link found yet. You can skip this." : "Check for links you already set up."
        }
        Flow {
            Layout.fillWidth: true
            spacing: 10
            Action { visible: !!root.site; text: "Open public website"; onClicked: root.account.website ? accounts.websiteAction(false) : manager.openConfiguredWebsite() }
            Action { visible: !!root.site; text: "Copy public link"; onClicked: root.account.website ? accounts.websiteAction(true) : manager.copyConfiguredWebsite() }
            Action { text: "Check links"; onClicked: manager.check("diagnostics") }
            Action { text: "Public access"; onClicked: root.shell.showStep("filen") }
        }
        Copy {
            text: root.device.busy ? "Checking links…" : root.device.status
            visible: !root.device.localStarting && (root.device.busy || root.device.status === "Website link copied." || root.device.status.indexOf("Could not open") === 0)
        }
        ColumnLayout {
            visible: !root.shell.linksOnly
            Layout.fillWidth: true
            spacing: 10
        Copy { text: "Cloud backup"; font.bold: true }
        Copy { text: (root.account.destination ? "Filen folder · " + root.account.destination.slice(1).split("/").join(" › ") + "\n" : "") +
                     "Last backup setting · " + (root.progress.backup || "Unknown") + "\nLast verified USB sample · " + (root.account.verified || "No saved result") }
        Action { text: "Review backup"; onClicked: root.shell.showStep("filen") }
        }
        Action { text: "Done"; enabled: root.free; onClicked: { if (!root.shell.linksOnly && root.progress.ready) checklist.saveStep(""); root.returnHome() } }
    }
    Copy {
        visible: !root.free && root.device.busy && root.step === "test"
        text: "Checking the protected USB storage…"
    }
    Flow {
        Layout.fillWidth: true
        spacing: 8
        visible: root.free && root.step !== "finish"
        Action { visible: root.index > 1; text: "Back"; onClicked: root.shell.showStep(root.step === "filen" ? "remote" : root.stages[root.index - 1]) }
        Action { text: "Save and exit"; enabled: root.free; onClicked: root.returnHome() }
    }
}
