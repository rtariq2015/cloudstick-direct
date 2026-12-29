import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "ui" as Ui

ColumnLayout {
    id: root
    required property var shell
    property bool guided: false
    required property var controller
    required property var bridge
    readonly property var theme: shell.designTheme
    readonly property var view: controller.state
    readonly property string phase: view.phase
    readonly property string device: bridge.state.selected || ""
    readonly property bool inputStep: ["administrator", "email", "password", "mfa"].includes(phase)
    readonly property var prompts: ({
        administrator: "Authorize this check with the CloudStick administrator password.",
        new: "Sign in to Filen. This CloudStick will save unencrypted account access so backup can run with Manager closed. Anyone who can read the saved credentials can access your account.",
        expired: "Your saved Filen sign-in expired. Sign in again with the same account. The previous sign-in and backup history will be preserved.",
        email: "Enter your Filen email address.",
        password: "Enter your Filen password.",
        mfa: "Enter the six-digit code from your authenticator.",
        folder: "Choose an empty folder just for this CloudStick. Manager can create the suggested folder or a new one for you.",
        enable: "Turn on automatic backup? The entire USB drive can upload immediately, including files outside the website folder. This is a one-way backup. Do not rely on it for version history or recovery after deletion.",
        pause: "Automatic backup is enabled and running. Pause it to stop uploads and automatic startup.",
        resume: "Backup is paused. Resuming enables automatic startup and can immediately upload the entire USB drive, including files outside the website folder.",
        "pause-repair": "Backup failed or stopped. Pause automatic startup and check the saved sign-in? Your backup history stays in place.",
        "pausing-repair": "Checking that automatic backup has stopped…",
        "repair-stopped": "Backup is paused. Checking the saved account and folder…",
        restart: "Restart automatic backup? This clears any startup failure and enables automatic startup. The entire USB drive can upload immediately, including files outside the website folder.",
        "pause-offline": "Backup is running, but the saved account or folder could not be verified. You can still pause uploads on this CloudStick.",
        "pause-expired": "Filen sign-in expired. Pause automatic backup before renewing the saved sign-in.",
        connect: "Connect this CloudStick to your Tailscale account for private access? This does not publish a website.",
        browser: "Open the official Tailscale page in your browser to sign in this CloudStick.",
        public: "Publish " + view.origin + " on the internet? Anyone can reach the sign-in page. A website password is required. Setup may update the website address and recovery labels, restart the website and keep it public after reboot.",
        publishing: "Setting up the website and checking that it requires a password…",
        connecting: "Waiting for Tailscale to provide a sign-in page…",
        selecting: "Checking access to the selected Filen folder…",
        "checking-cloud": "Automatic backup was enabled and running at the last check. Checking cloud access again…",
        enabling: "Checking settings and automatic startup…",
        pausing: "Pausing uploads and checking that they stopped…",
        verifying: "Checking the connection on this CloudStick…",
        starting: "Connecting securely and checking the existing settings…"
    })
    readonly property var actions: ({
        new: "Sign in to Filen", expired: "Sign in again", enable: "Turn on automatic backup",
        "pause-repair": "Pause and check account", restart: "Restart automatic backup",
        "pause-offline": "Pause backup", pause: "Pause backup", resume: "Resume backup", "pause-expired": "Pause and sign in again",
        connect: "Connect this CloudStick", public: "Publish password-protected website"
    })
    onPhaseChanged: {
        field.clear()
        folderName.clear()
        folder.currentIndex = 0
        if (inputStep && visible) Qt.callLater(function() { field.forceActiveFocus() })
    }
    onVisibleChanged: if (!visible) field.clear()
    spacing: theme.gap
    component Copy: Ui.Body { theme: root.theme; Layout.fillWidth: true; wrapMode: Text.Wrap }
    component Action: Ui.Button { theme: root.theme }
    Ui.PageHeader {
        visible: !root.guided
        theme: root.theme
        title: view.busy && view.action === "guide-filen" ? "Set up cloud backup" : "Account setup"
        subtitle: view.busy ? view.device + (view.route ? (view.route === "tailscale" ? " · Tailscale" : " · Local") : "") : device || "Choose a CloudStick to continue."
    }
    Action { visible: !device; text: "Choose a CloudStick"; onClicked: root.shell.selectedPage = "Devices" }
    Copy {
        visible: view.busy || !!view.message
        text: view.message || root.prompts[phase] || "Checking the result on your CloudStick…"
        objectName: "accountProgress"
        Accessible.role: Accessible.StaticText
    }
    Copy { visible: view.action === "guide-private" && (view.busy || !!view.result); text: "This computer · " + view.local }
    Copy { visible: !!view.identity && phase !== "error"; text: "Filen account · " + view.identity }
    Copy {
        visible: !!view.destination && phase !== "error" && phase !== "selecting"
        text: "Source · USB files on " + view.device + "\n" + (phase === "folder" ? "Suggested folder" : "Filen folder") + " · " + view.destination.slice(1).split("/").join(" › ")
    }
    RowLayout {
        visible: root.inputStep
        Layout.fillWidth: true
        function sendEntry() {
            if (field.tooLong) return
            const entry = field.text
            field.clear()
            root.controller.submit(entry)
        }
        id: form
        Ui.AdminInput {
            id: field
            objectName: "accountEntry"
            theme: root.theme
            Layout.fillWidth: true
            administrator: root.phase === "administrator"
            maximumLength: administrator ? 1024 : root.phase === "mfa" ? 6 : 256
            placeholderText: phase === "email" ? "Filen email" : phase === "mfa" ? "Verification code" :
                phase === "password" ? "Filen password" : "Device administrator password"
            Accessible.name: placeholderText
            echoMode: phase === "email" ? TextInput.Normal : TextInput.Password
            inputMethodHints: Qt.ImhSensitiveData | Qt.ImhNoPredictiveText | (phase === "email" ? Qt.ImhEmailCharactersOnly : Qt.ImhHiddenText)
            onAccepted: if (text.length) form.sendEntry()
        }
        Action { text: "Continue"; enabled: !!field.text && !field.tooLong; emphasis: true; onClicked: form.sendEntry() }
    }
    Ui.Body {
        theme: root.theme
        Layout.fillWidth: true
        visible: field.visible && !!text
        color: field.tooLong ? theme.danger : theme.warning
        text: field.warning
    }
    ColumnLayout {
        visible: phase === "folder"
        Layout.fillWidth: true
        Ui.Select {
            id: folder
            objectName: "accountFolder"
            theme: root.theme
            Layout.fillWidth: true
            Accessible.name: "Backup folder"
            model: ["Use suggested folder · " + view.destination, "Create a new folder"].concat(Array.from(view.options).map(name => "Use " + name))
        }
        Copy { text: "Shows up to 60 supported top-level folders. New names can contain letters A–Z, numbers, hyphens and underscores." }
        Ui.Input {
            id: folderName
            theme: root.theme
            visible: folder.currentIndex === 1
            Layout.fillWidth: true
            placeholderText: "New folder name"
            Accessible.name: placeholderText
            validator: RegularExpressionValidator { regularExpression: /[A-Za-z0-9_-]{1,64}/ }
        }
        Action {
            text: folder.currentIndex === 1 ? "Create and check folder" : folder.currentIndex === 0 ? "Create or check suggested folder" : "Check selected folder"
            enabled: folder.currentIndex >= 0 && (folder.currentIndex !== 1 || folderName.acceptableInput)
            emphasis: true
            onClicked: root.controller.submit(folder.currentIndex === 0 ? "default" : folder.currentIndex === 1 ? "new " + folderName.text : "use " + view.options[folder.currentIndex - 2])
        }
    }
    Flow {
        Layout.fillWidth: true
        spacing: 8
        Action { objectName: "accountApprove"; visible: !!root.actions[phase]; text: root.actions[phase] || ""; emphasis: true; onClicked: root.controller.submit("approve") }
        Action { visible: view.browser; text: "Open Tailscale sign-in"; emphasis: true; onClicked: root.controller.openLogin() }
        Action { visible: view.busy && !["publishing", "enabling", "pausing", "pausing-expired", "pausing-repair", "finishing", "error"].includes(phase); text: "Cancel"; onClicked: root.controller.cancel() }
        Action { visible: view.website; text: "Open website"; emphasis: true; onClicked: root.controller.websiteAction(false) }
        Action { visible: view.website; text: "Copy link"; onClicked: root.controller.websiteAction(true) }
        Action {
            visible: !root.guided && view.result === "private"
            text: root.bridge.state.privateAddress ? "Check private connection" : "Set up private address"
            onClicked: {
                if (root.bridge.state.privateAddress) root.shell.checkAccountDevice(device, "tailscale", root.bridge.state.authentication)
                else root.shell.selectedPage = "Devices"
            }
        }
    }
    Action {
        visible: !root.guided && !!view.checked
        text: view.result === "running" ? "Check a USB backup" : "View backup status"
        onClicked: root.shell.selectedPage = "Backup"
    }
    ColumnLayout {
        visible: !root.guided && !view.busy && !!device
        Layout.fillWidth: true
        spacing: root.theme.gap
        Copy { text: "Before you start, safely eject the USB drive and unplug the USB data cable. Keep the CloudStick powered separately and connected to the network. Use a prepared test device and sample files only." }
        Ui.AccountCard {
            theme: root.theme; kind: "Backup"; title: "Cloud backup with Filen"
            description: "Sign in, choose a folder and review automatic backup. You can check a USB backup afterward."
            Action { objectName: "setupCloudBackup"; text: view.action === "guide-filen" ? "Check backup settings" : "Set up cloud backup"; emphasis: true; onClicked: root.controller.start("guide-filen") }
        }
        Ui.AccountCard {
            theme: root.theme; kind: "Devices"; title: "Private access from my devices"
            description: "This computer · " + view.local + "\nCloudStick · Use your laptop browser to sign in. No public website needed."
            Action { text: "Check or connect Tailscale"; onClicked: root.controller.start("guide-private") }
        }
        Ui.AccountCard {
            theme: root.theme; kind: "Overview"; title: "Optional public website"
            description: "Open from a browser without installing Tailscale. Check the website or review password-protected public access."
            Action { text: "Review website access"; onClicked: root.controller.start("guide-website") }
        }
    }
}
