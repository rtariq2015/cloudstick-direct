import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs as Dialogs
import QtQuick.Layouts
import "ui" as Ui

Rectangle {
    id: root
    Dialogs.FolderDialog {
        id: setupFolder
        title: "Choose the CloudStick setup folder"
        onAccepted: root.controller.chooseSetupKit(selectedFolder)
    }
    objectName: "installationWorkspace"
    enabled: !root.shell.updateBlocked
    required property var shell
    required property var controller
    required property var managerBridge
    readonly property var view: controller.state
    readonly property string selectedCardLabel: {
        var card = view.sd.cards.find(function(c) { return c.id === root.view.sd.targetId })
        return card ? card.label : "No card selected"
    }
    readonly property string sdHeading: {
        switch (view.sd.phase) {
        case "applying": return "Preparing card"
        case "prepared-offline": return view.sd.ejectStatus === "ejected" ? "Start your Raspberry Pi" : "Safely eject your card"
        case "review-required":
        case "outcome-unknown": return "Preparation stopped—review needed"
        default: return "Review installation"
        }
    }
    readonly property bool compact: root.height < 630
    readonly property bool sdMethod: view.method === "sd-card"
    readonly property int stage: sdMethod ? (view.step === 0 ? 0 : sdSection + 1) : view.step
    readonly property bool finishedCard: view.sd.phase === "prepared-offline"
    readonly property bool recovery: view.sd.phase === "review-required" || view.sd.phase === "outcome-unknown"
    readonly property string title: !sdMethod ? (view.steps[view.step] || "Set up CloudStick") :
        view.step === 0 ? (view.sd.locked ? "Review your previous installation" : "Set up a new CloudStick") :
        sdSection === 0 ? "Insert your SD card" : sdSection === 1 ? "Personalize CloudStick" : sdHeading
    readonly property string subtitle: !sdMethod ? "" :
        view.step === 0 ? (view.sd.locked ? "" : "First, get your Raspberry Pi Zero 2 W and a spare SD card.") :
        sdSection === 0 ? "Insert a card with Raspberry Pi OS already installed." :
        sdSection === 1 ? "Choose your website login and optional features." : ""
    readonly property string stageIcon: recovery ? "Diagnostics" : finishedCard && view.sd.ejectStatus === "ejected" ?
        "Devices" : sdMethod && sdSection === 1 && view.step > 0 ? "Settings" :
        sdMethod && (sdSection === 0 && view.step > 0 || finishedCard) ? "Root disk" : "Installation"
    // Presentation only: controller still owns every readiness/write/consent gate.
    Ui.Theme { id: fallbackTheme; dark: root.shell.dark }
    readonly property var style: root.shell.designTheme || fallbackTheme
    property int sdSection: 0
    property int lastStep: 0
    property bool advancedPackage: false
    function reveal(item) {
        var point = item.mapToItem(body, 0, 0)
        var target = body.contentY
        if (point.y < 16) target += point.y - 16
        else if (point.y + item.height > body.height - 16) target += point.y + item.height - body.height + 16
        body.contentY = Math.max(0, Math.min(target, body.contentHeight - body.height))
    }
    function showSdSection(section) { sdSection = section; body.contentY = 0 }
    function finishOnPi() { root.shell.openPreparedPiCheck() }
    onViewChanged: {
        if (lastStep !== view.step) {
            body.contentY = 0
            lastStep = view.step
            if (view.method === "sd-card" && !view.sd.locked)
                sdSection = 0
        }
        if (view.sd.phase === "prepared-offline") sdSection = 3
        else if (view.sd.locked) sdSection = 2
    }
    Component.onCompleted: root.controller.guardWindow(root.shell)
    Connections {
        target: root.controller
        function onClearSecrets() { sdUsername.clear(); sdPassword.clear(); sdMaintenance.clear() }
    }
    Connections {
        target: root.shell
        function onActiveFocusItemChanged() {
            var item = root.shell.activeFocusItem
            if (!item) return
            var ancestor = item
            while (ancestor && ancestor !== body.contentItem) ancestor = ancestor.parent
            if (ancestor) Qt.callLater(function() { root.reveal(item) })
        }
        function onSelectedPageChanged() {
            if ((root.view.sd.phase === "applying" || root.view.sd.ejectStatus === "ejecting") && root.shell.selectedPage !== "Installation")
                root.shell.selectedPage = "Installation"
            else if (root.shell.selectedPage !== "Installation") {
                updates.leaveInstallation()
                sdUsername.clear(); sdPassword.clear(); sdMaintenance.clear()
                root.controller.dismissSdCredentials()
            }
        }
    }
    color: shell.bg
    component Copy: Ui.Body { theme: root.style; Layout.fillWidth: true }
    component Action: Ui.Button { theme: root.style }
    component Input: Ui.Input {
        theme: root.style
        required property string field
        implicitHeight: 44; Layout.fillWidth: true
        text: root.view.fields[field]; enabled: !root.view.busy && !root.view.sd.locked
        color: root.shell.ink; placeholderTextColor: root.shell.muted
        selectByMouse: true
        onTextEdited: root.controller.setField(field, text)
        onActiveFocusChanged: if (activeFocus) root.reveal(this)
    }
    component Secret: Ui.Input {
        theme: root.style
        Layout.fillWidth: true; implicitHeight: 44; echoMode: TextInput.Password
        color: root.shell.ink; placeholderTextColor: root.shell.muted; selectByMouse: true
        enabled: !root.view.busy && !root.view.sd.locked
        onTextEdited: root.controller.credentialsEdited()
        onActiveFocusChanged: if (activeFocus) root.reveal(this)
    }
    component Toggle: Ui.Toggle { theme: root.style; Layout.fillWidth: true }
    Ui.Card {
        id: frame
        theme: root.style
        anchors.horizontalCenter: parent.horizontalCenter
        y: root.compact ? 12 : 24
        width: Math.min(root.width - 32, 720)
        height: Math.min(root.height - 2 * y, body.contentHeight + (footer.visible ? footer.implicitHeight + 26 : 0))
    }
    Flickable {
        id: body; objectName: "installationScroll"
        anchors.left: frame.left; anchors.right: frame.right; anchors.top: frame.top
        anchors.bottom: footer.visible ? footer.top : frame.bottom
        clip: true; contentHeight: content.implicitHeight + 32
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {
            policy: body.contentHeight > body.height + 1 ? ScrollBar.AlwaysOn : ScrollBar.AlwaysOff
        }
        ColumnLayout {
            id: content
            x: Math.round((body.width - width) / 2)
            y: 16
            width: body.width - 40
            spacing: root.compact ? 10 : 14
            RowLayout {
                Layout.fillWidth: true
                Copy {
                    objectName: "setupJourneyStage"
                    text: root.sdMethod ? "Step 1 of 8 · SD card" : "CloudStick setup"
                    font.weight: Font.DemiBold
                }
                Copy {
                    objectName: "installStepTitle"
                    Layout.fillWidth: false
                    text: root.sdMethod ? "Card task " + (root.stage + 1) + " of 5 · " + root.title :
                          (root.stage + 1) + " of 6 · " + root.title
                    Accessible.name: text
                    color: root.style.muted
                    font.pixelSize: root.style.secondarySize
                }
            }
            Ui.StepProgress {
                objectName: "installProgress"
                theme: root.style
                current: root.sdMethod ? 0 : root.stage
                count: root.sdMethod ? 8 : 6
            }
            ColumnLayout {
                Layout.fillWidth: true
                Layout.topMargin: root.compact ? 0 : 12
                Layout.bottomMargin: root.compact ? 0 : 8
                spacing: 8
                Ui.IconBadge {
                    theme: root.style
                    kind: root.stageIcon
                    size: root.compact ? 48 : 82
                    Layout.alignment: Qt.AlignHCenter
                }
                Copy {
                    objectName: root.sdMethod && root.view.step > 0 && root.sdSection >= 2 ? "sdPhaseHeading" : "wizardHeading"
                    text: root.title
                    horizontalAlignment: Text.AlignHCenter
                    font.pixelSize: root.style.titleSize
                    font.weight: Font.DemiBold
                    font.letterSpacing: -0.6
                }
                Copy {
                    visible: !!root.subtitle
                    text: root.subtitle
                    horizontalAlignment: Text.AlignHCenter
                    color: root.style.muted
                }
            }
            Ui.Card {
                visible: root.view.step === 0 && root.view.sd.locked
                theme: root.style
                color: root.style.subtle
                Layout.fillWidth: true
                implicitHeight: prior.implicitHeight + 32
                ColumnLayout {
                    id: prior
                    anchors.fill: parent
                    anchors.margins: 19
                    spacing: 10
                    Copy { text: "Manager saved a record of a previous card write. Review the record before touching the card."; color: root.style.muted }
                    Action { objectName: "reviewPreviousInstallation"; text: "Review previous installation"; emphasis: true; onClicked: previousInstall.open() }
                    Action { objectName: "resumeLockedPi"; visible: root.view.sd.previousWrite === "prepared-offline"; text: "Continue setup"; onClicked: root.finishOnPi() }
                }
            }
            Copy { visible: root.view.step === 0 && root.advancedPackage; text: "Installation method"; font.bold: true }
            Ui.Select { theme: root.style;
                objectName: "installMethod"; visible: root.view.step === 0 && root.advancedPackage; Layout.fillWidth: true; implicitHeight: 46
                model: ["SD card on this laptop (recommended)", "Existing Pi physical-console method"]
                currentIndex: root.view.method === "sd-card" ? 0 : 1
                enabled: !root.view.busy && !root.view.sd.locked
                onActivated: root.controller.setMethod(currentIndex === 0 ? "sd-card" : "pi-console")
            }
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 12
                visible: root.view.step === 0 && !root.view.sd.locked
                ColumnLayout {
                    Layout.fillWidth: true
                    visible: root.view.method === "sd-card"
                    spacing: 10
                    Ui.Message {
                        theme: root.style
                        Layout.fillWidth: true
                        text: "Your card needs Raspberry Pi OS 13 (64-bit) and a user named pi. Use Raspberry Pi Imager to put the system on the card first."
                    }
                    Ui.Details {
                        theme: root.style; Layout.fillWidth: true; title: "how to prepare the card"
                        Copy { text: "Use only a spare card. Imager erases everything on the card you choose."; font.bold: true }
                        Copy { text: "1. In Raspberry Pi Imager, choose Zero 2 W, Raspberry Pi OS 64-bit (Trixie) and the spare card." }
                        Copy { text: "2. Set the username to pi. Choose a Pi password and add your home Wi-Fi." }
                        Copy { text: "3. Turn on SSH so Manager can connect. Choose password authentication. Write the card and safely eject it." }
                        Copy { text: "4. Put the card in the Pi while it is off. Connect a screen and keyboard. Plug power into PWR IN. Leave USB empty." }
                        Copy { text: "5. Finish setup on the Pi. Choose Shut Down. Wait until it is off before you unplug power and return the card to this computer." }
                        Action { text: "Open Raspberry Pi Imager website"; onClicked: Qt.openUrlExternally("https://www.raspberrypi.com/software/") }
                    }
                    Copy {
                        text: "Have a CloudStick setup folder? Choose it below. Otherwise, check online for the setup files."
                        visible: !root.view.verified
                        color: root.style.muted
                    }
                    Action {
                        objectName: "chooseSetupKit"
                        text: "Choose setup folder…"
                        emphasis: true
                        visible: !root.view.verified
                        enabled: updates.state.canCheck && !root.view.busy
                        onClicked: setupFolder.open()
                    }
                    BusyIndicator { running: updates.state.checkingForSetup || root.view.busy; visible: running }
                    Copy {
                        objectName: "setupKitStatus"
                        visible: root.view.busy || root.view.message.startsWith("Setup files")
                        text: root.view.message
                        color: root.shell.accent
                    }
                    Copy {
                        text: updates.state.message
                        color: root.style.muted
                        visible: !root.view.verified && (updates.state.checkingForSetup || updates.state.availableVersion !== "Not checked" ||
                                 updates.state.message !== "Check for CloudStick updates.")
                    }
                    Action {
                        text: "Open laptop updates"
                        visible: !updates.state.checkingForSetup && updates.state.updateAvailable && !updates.state.setupComponentMatches
                        onClicked: root.shell.selectedPage = "Updates"
                    }
                }
            Action {
                objectName: "installResumeOnPi"
                visible: root.view.step === 0 && !root.view.sd.locked
                text: root.view.sd.locked ? "The Pi is already running · Check my Pi" : "Card already prepared? Check my Pi"
                enabled: !root.view.busy && root.view.sd.phase !== "applying" && root.view.sd.ejectStatus !== "ejecting"
                onClicked: root.finishOnPi()
            }
                Action { text: root.advancedPackage ? "Hide advanced installation options" : "Advanced installation options"; onClicked: root.advancedPackage = !root.advancedPackage }
                ColumnLayout { Layout.fillWidth: true; spacing: 12; visible: root.advancedPackage
                Copy { text: "Package source" }
                Ui.Select { theme: root.style;
                    objectName: "installPackageMode"; Layout.fillWidth: true; implicitHeight: 44
                    model: ["GitHub release · recommended", "Local candidate · qualification", "Advanced · signed publisher release"]
                    currentIndex: ["github-release", "local-candidate", "publisher-signature"].indexOf(root.view.mode)
                    enabled: !root.view.busy && !root.view.sd.locked
                    onActivated: root.controller.setMode(["github-release", "local-candidate", "publisher-signature"][currentIndex])
                }
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 12; visible: root.view.mode === "github-release"
                    Copy { text: "Fixed repository: rtariq2015/cloudstick-direct. Nothing is fetched until you choose an action. No signing keys or account credentials are needed." }
                    Action { objectName: "installLoadReleases"; text: "Load releases"; enabled: !root.view.busy && !root.view.sd.locked; onClicked: root.controller.loadReleases() }
                    Copy { visible: root.view.method === "sd-card"; text: "Choose the Pi software release, not the laptop Manager version. This SD-card preparation currently accepts v0.6.0+candidate3; the laptop may have a newer Manager."; color: root.shell.muted }
                    Copy { objectName: "installReleaseState"; text: root.view.releaseState; color: root.shell.muted }
                    Ui.Select { theme: root.style;
                        objectName: "installReleaseSelection"; Layout.fillWidth: true; implicitHeight: 44
                        model: root.view.releases.map(function(r) { return r.tag + (r.name ? " · " + r.name : "") + (r.prerelease ? " · PRERELEASE" : "") })
                        currentIndex: root.view.releases.findIndex(function(r) { return r.id === root.view.releaseId })
                        displayText: currentIndex < 0 ? "Choose a published release" : currentText
                        enabled: !root.view.busy && !root.view.sd.locked && root.view.releases.length > 0
                        onActivated: root.controller.selectRelease(root.view.releases[currentIndex].id)
                    }
                    Action { objectName: "installResolveRelease"; text: "Resolve selected release"; enabled: root.view.releaseId > 0 && !root.view.busy; onClicked: root.controller.resolveRelease() }
                }
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 12; visible: root.view.mode !== "github-release"
                    Copy { text: root.view.mode === "local-candidate" ? "Select an existing candidate and its canonical release.manifest.json. The expected SHA256 comes from the manifest, never from relabeling the candidate's own hash as independent proof." : "Advanced signed verification: independently confirm the publisher key and exact release identity. Selecting a key file alone is not authentication." }
                    Copy { text: "Debian package file" }
                    Input { objectName: "installPackage"; field: "package"; placeholderText: "/path/to/cloudstick-installer_1.0_all.deb" }
                    Copy { text: "Canonical release manifest" }
                    Input { objectName: "installManifest"; field: "manifest"; placeholderText: "/path/to/release.manifest.json" }
                    ColumnLayout {
                        objectName: "installAdvancedControls"; Layout.fillWidth: true; spacing: 12
                        visible: root.view.mode === "publisher-signature"
                        Copy { text: "Detached release signature" }
                        Input { objectName: "installSignature"; field: "signature" }
                        Copy { text: "Independently trusted publisher public key" }
                        Input { objectName: "installPublisherKey"; field: "public_key" }
                        Copy { text: "Expected release version · independently confirmed" }
                        Input { objectName: "installExpectedVersion"; field: "expected_version" }
                        Copy { text: "Expected source commit · independently confirmed" }
                        Input { objectName: "installExpectedCommit"; field: "expected_commit" }
                        Toggle { objectName: "installTrustPublisher"; text: "I independently verified this publisher key and expected release identity"; checked: root.view.trustConfirmed; enabled: !root.view.busy && !root.view.sd.locked; onToggled: root.controller.acknowledgeTrust(checked) }
                    }
                }
                Copy {
                    objectName: "installReleaseIdentity"; visible: Object.keys(root.view.release).length > 0
                    text: "Manifest identity · version " + (root.view.release.version || "") + "\nSource commit: " + (root.view.release.source_commit || "") + "\nPackage: " + (root.view.release.filename || "") + "\nSHA256: " + (root.view.release.sha256 || "") + "\nSize: " + (root.view.release.size || "") + " bytes"
                    color: root.shell.muted
                }
                Action { objectName: "installVerifyRelease"; text: root.view.mode === "github-release" ? "Download and verify" : root.view.mode === "local-candidate" ? "Verify SHA256 and stage" : "Authenticate and stage package"; enabled: root.view.canVerify; onClicked: root.controller.verifyRelease() }
                Copy { visible: root.view.mode !== "publisher-signature"; text: "SHA256 checks package integrity against the selected manifest. It does not independently authenticate the publisher. A staged package grants no installation authority."; color: root.shell.muted }
                Copy { visible: root.view.verified; text: "Verified local artifact: " + root.view.verifiedArtifact; color: root.shell.muted }
                }
            }

            ColumnLayout {
                Layout.fillWidth: true; spacing: 12; visible: root.view.method === "pi-console" && root.view.step === 1
                Copy { text: "Register and check the fresh device"; font.bold: true }
                Copy { text: "Use Devices for manual registration, independent SSH identity verification and explicit compatibility checks. A check uses the selected device's existing connection approval. Nothing connects automatically." }
                Action { objectName: "installOpenDevices"; text: "Open Devices"; onClicked: root.shell.selectedPage = "Devices" }
                Copy { text: "Selected device: " + (root.managerBridge.state.selected || "None") }
                Action { objectName: "installCheckDevice"; text: "Check selected device"; enabled: !root.managerBridge.state.busy && root.managerBridge.state.selection.length === 1; onClicked: root.managerBridge.check("compatibility") }
                Copy { objectName: "installDeviceResult"; text: root.managerBridge.state.result; color: root.shell.muted; font.pixelSize: root.style.secondarySize }
                Toggle { objectName: "installFreshReviewed"; text: "I reviewed the selected device and compatibility result for this fresh Pi. This acknowledgement is not a passed check or installation approval."; checked: root.view.freshReviewed; enabled: !root.view.busy && !root.view.sd.locked; onToggled: root.controller.reviewFreshDevice(checked) }
                Copy { text: "The protected installer will check the actual local device again. Stop if it is the working CloudStick, not fresh, unsupported, or USB is attached."; color: root.shell.muted }
            }

            ColumnLayout {
                Layout.fillWidth: true; spacing: 12
                visible: root.view.method === "sd-card" && root.view.step > 0 && root.sdSection === 0
                Copy { text: "Use only the new card from your powered-off Pi. Keep the original working card separate."; color: root.shell.muted }
                Ui.Message {
                    theme: root.style
                    Layout.fillWidth: true
                    visible: !root.view.sd.cards.length
                    text: "Open Files. Click each of the two drives on your new SD card. Then choose Find SD cards here."
                }
                Ui.Select { theme: root.style;
                    objectName: "sdCards"; visible: root.view.sd.cards.length > 0; Layout.fillWidth: true; implicitHeight: 44
                    model: root.view.sd.cards.map(function(c) { return c.label + " · " + c.id })
                    currentIndex: root.view.sd.cards.findIndex(function(c) { return c.id === root.view.sd.targetId })
                    displayText: currentIndex < 0 ? "Choose your SD card by name and size" : currentText
                    enabled: !root.view.busy && !root.view.sd.locked
                    onActivated: root.controller.selectCard(root.view.sd.cards[currentIndex].id)
                }
                Ui.Message {
                    theme: root.style
                    visible: root.view.sd.needsFirstStart
                    Layout.fillWidth: true
                    text: "The card needs more space. If it is new, safely eject both drives. Start the Pi once and choose Shut Down on its desktop. When it is off, return the card here and check again. CloudStick needs 26.25 GiB free."
                }
                Copy { objectName: "sdAdministratorAccess"; visible: !root.view.sd.needsFirstStart && root.view.sd.cards.length > 0; text: "Card checks may ask for this laptop’s administrator password. The card keeps its existing Pi network and login settings."; color: root.shell.muted }
                Ui.Message {
                    theme: root.style
                    visible: root.view.sd.inspected
                    Layout.fillWidth: true
                    text: "The selected card passed the readiness checks."
                }
                Ui.Details {
                    theme: root.style
                    visible: root.view.sd.checks.length > 0
                    Layout.fillWidth: true
                    title: "Card check details"
                    expanded: root.view.sd.checks.length > 0 && !root.view.sd.inspected
                    Repeater { model: root.view.sd.checks
                        delegate: Copy { required property var modelData; text: (modelData.ok ? "Passed · " : "Blocked · ") + modelData.name + " · " + modelData.detail } }
                    Copy { objectName: "sdMissingPackages"; visible: root.view.sd.missingPackages.length > 0; text: "Packages to install on first boot · " + root.view.sd.missingPackages.join(", ") }
                }
                Copy { objectName: "sdBlockedHelp"; visible: root.view.sd.checks.length > 0 && !root.view.sd.inspected
                    text: "This card needs review before you can continue. Nothing was written. Do not erase existing CloudStick files or format the card to get past this check; use the check details above for recovery guidance." }
            }
            ColumnLayout {
                Layout.fillWidth: true; spacing: 12
                visible: root.view.method === "sd-card" && root.view.step > 0 && root.sdSection === 1
                Copy { text: "Choose a website login and a different password for maintenance. Save both in your password manager; CloudStick cannot show them later. These are separate from your Pi and cloud accounts."; color: root.shell.muted }
                Secret { id: sdUsername; objectName: "sdUsername"; Layout.fillWidth: true; implicitHeight: 44; echoMode: TextInput.Password; placeholderText: "New website username"; enabled: !root.view.busy && !root.view.sd.locked; onTextEdited: root.controller.credentialsEdited() }
                Secret { id: sdPassword; objectName: "sdPassword"; Layout.fillWidth: true; implicitHeight: 44; echoMode: TextInput.Password; placeholderText: "New website password"; enabled: !root.view.busy && !root.view.sd.locked; onTextEdited: root.controller.credentialsEdited() }
                Secret { id: sdMaintenance; objectName: "sdMaintenance"; Layout.fillWidth: true; implicitHeight: 44; echoMode: TextInput.Password; placeholderText: "Different password for maintenance / repairs"; enabled: !root.view.busy && !root.view.sd.locked; onTextEdited: root.controller.credentialsEdited() }
                Action { objectName: "sdHashCredentials"; text: root.view.sd.credentialsReady ? "Local credentials ready" : "Save website login for this installation"; enabled: !root.view.busy && !root.view.sd.locked && sdUsername.text.length > 0 && sdPassword.text.length > 0 && sdMaintenance.text.length > 0; onClicked: root.controller.submitCredentials(sdUsername.text, sdPassword.text, sdMaintenance.text) }
                Copy { text: "Account sign-in, uploads and public website access need your approval after boot."; color: root.shell.muted }
            }

            ColumnLayout {
                Layout.fillWidth: true; spacing: 12; visible: (root.view.method === "pi-console" && root.view.step === 2) || (root.view.method === "sd-card" && root.view.step > 0 && root.sdSection === 1)
                Copy { text: "USB, website and core"; font.bold: true }
                Copy { text: "Device display name" }
                Input { objectName: "installDeviceLabel"; field: "device_label" }
                Copy { text: "Virtual USB storage · 16 GiB" }
                Copy { text: "Folder on your virtual USB drive · one folder name" }
                Input { objectName: "installFolder"; field: "shared_folder" }
                Copy { visible: root.view.method === "pi-console"; text: "Website username and two distinct passwords are entered only at the protected fresh-Pi console. This page never receives or stores them. Core setup retains the existing dependency and device safeguards."; color: root.shell.muted }
                Toggle { objectName: "installTailscale"; text: root.view.method === "sd-card" ? "Set up remote access with Tailscale after boot" : "Include Tailscale account connection / public website setup"; checked: root.view.fields.enable_tailscale; enabled: !root.view.busy && !root.view.sd.locked; onToggled: root.controller.setField("enable_tailscale", checked) }
                Copy { visible: root.advancedPackage; text: "Tailscale client remains a core prerequisite. Account connection and public Funnel activation require their existing separate approvals."; color: root.shell.muted }
                Copy { visible: root.view.method === "pi-console"; text: "Operating environment" }
                Copy { objectName: "sdPreserveMode"; visible: root.view.method === "sd-card"; text: "Keep the Pi’s current desktop/headless setup" }
                Ui.Select { theme: root.style; objectName: "installOperatingMode"; visible: root.view.method !== "sd-card"; Layout.fillWidth: true; implicitHeight: 44
                    model: root.view.method === "sd-card" ? ["preserve"] : ["preserve", "headless", "desktop"]; enabled: !root.view.busy && !root.view.sd.locked
                    currentIndex: model.indexOf(root.view.fields.operating_mode)
                    onActivated: root.controller.setField("operating_mode", currentText) }
                Copy { visible: root.advancedPackage; text: root.view.method === "sd-card" ? "The card keeps its existing desktop or headless startup, Wi-Fi and SSH settings. This installation does not switch between desktop and headless." : "Preserve keeps the current boot target. Desktop requires an existing desktop; no desktop packages are installed. Configure Wi-Fi in Imager or the fresh Pi's existing NetworkManager tools."; color: root.shell.muted }
                Toggle { objectName: "installFilen"; text: root.view.method === "sd-card" ? "Set up automatic Filen backup after boot" : "Include native Pi Filen automatic backup"; checked: root.view.fields.enable_filen; enabled: !root.view.busy && !root.view.sd.locked; onToggled: root.controller.setField("enable_filen", checked) }
                Copy { visible: root.view.fields.enable_filen; text: "Private folder in your Filen account · use a separate folder for this Pi" }
                Input { objectName: "installFilenDestination"; field: "filen_destination"; visible: root.view.fields.enable_filen; enabled: root.view.fields.enable_filen && !root.view.busy }
                Copy { visible: root.view.fields.enable_filen; text: "After boot, connect Filen and approve uploads for this private folder."; color: root.shell.muted }
            }



            ColumnLayout {
                Layout.fillWidth: true; spacing: 12; visible: root.view.method === "pi-console" && root.view.step === 3
                Copy { text: "Review before the physical-console handoff"; font.bold: true }
                Copy { text: "Verified SHA256: " + root.view.releaseSha256 + "\nDevice label: " + root.view.fields.device_label + "\nUSB: 16 GiB · folder " + root.view.fields.shared_folder + "\nBoot target: " + root.view.fields.operating_mode + "\nTailscale connection: " + (root.view.fields.enable_tailscale ? "requested" : "not requested") + "\nFilen automatic backup: " + (root.view.fields.enable_filen ? root.view.fields.filen_destination : "not requested") }
                Action { objectName: "installBuildPlan"; text: "Prepare protected-console plan"; enabled: root.view.verified && !root.view.busy; onClicked: root.controller.buildPlan() }
                Copy { text: "On the fresh Pi, separately approve installation of the exact verified package, detach the USB data cable and use the physical tty console. SSH and graphical pseudo-terminals cannot substitute. Root prompts, freshness checks, protected storage, checkpoints and postconditions remain mandatory. No commands run from this page."; color: root.shell.muted }
                Repeater { model: root.view.recipe.prerequisites || []
                    delegate: Copy { required property string modelData; text: "• " + modelData; color: root.shell.muted } }
                Repeater { model: root.view.recipe.warnings || []
                    delegate: Copy { required property string modelData; text: modelData; color: root.shell.muted } }
            }

            ColumnLayout {
                Layout.fillWidth: true; spacing: 12; visible: root.view.method === "pi-console" && root.view.step === 4
                Copy { text: "Native Filen setup, sign-in and activation"; font.bold: true }
                Copy { text: "Requested source: /mnt/cloudstick_ro (whole mount)\nMode: localBackup\nCloud destination: " + root.view.fields.filen_destination }
                Copy { text: "Follow the existing Pi console flow. Keep credentials there; never enter them in Manager, JSON or logs. Preserve existing native account credentials. Configure, sign-in, service activation and verified backup transfer are separate states."; color: root.shell.muted }
                Copy { objectName: "installFilenTruth"; text: "Configuration: unverified · Account/sign-in: unverified\nService activation: unverified · Cloud folder/account: unverified\nBackup transfer: pending independent verification"; color: root.shell.muted }
                ColumnLayout {
                    Layout.fillWidth: true; visible: root.view.consoleStage.id === "configure_filen"
                    Copy { text: "After configure-filen, record which native sign-in path was used (guidance only)" }
                    Ui.Select { theme: root.style;
                        objectName: "installFilenSignIn"; Layout.fillWidth: true; implicitHeight: 44
                        model: ["Not observed yet", "Sign-in deferred · show native authentication step", "Existing credentials preserved · skip authentication", "Signed in during configuration · skip authentication"]
                        currentIndex: ["unknown", "deferred", "preserved", "signed-in"].indexOf(root.view.filenSignIn)
                        onActivated: root.controller.setFilenSignIn(["unknown", "deferred", "preserved", "signed-in"][currentIndex])
                    }
                }
                Copy { text: "Authentication is shown only if sign-in was deferred during configure-filen. Service state alone never proves the correct account, cloud folder creation or a completed transfer."; color: root.shell.muted }
            }

            Rectangle {
                objectName: "installConsoleCard"; Layout.fillWidth: true
                visible: root.view.method === "pi-console" && (root.view.step === 3 || root.view.step === 4) && Object.keys(root.view.consoleStage).length > 0
                implicitHeight: stageColumn.implicitHeight + 28
                color: root.shell.surface; border.color: root.shell.line; radius: 8
                ColumnLayout {
                    id: stageColumn; anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 14; spacing: 10
                    Copy { text: "Console instruction " + (root.view.consoleIndex + 1) + " of " + root.view.consoleCount; color: root.shell.muted }
                    Copy { objectName: "installConsoleTitle"; text: root.view.consoleStage.title || ""; font.bold: true }
                    Copy { text: root.view.consoleStage.detail || ""; color: root.shell.muted }
                    TextArea { objectName: "installConsoleCommand"; Layout.fillWidth: true
                        visible: (root.view.consoleStage.argv || []).length > 0
                        readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap
                        text: root.view.consoleStage.command || ""; textFormat: TextEdit.PlainText; color: root.shell.ink
                        background: Rectangle { color: root.shell.subtle; radius: 5 } }
                    Copy { text: "Run only with the required separate approvals on the fresh Pi's physical console. Stop on failure or uncertain checkpoint; do not replay automatically."; color: root.shell.muted }
                    Action { objectName: "installAcknowledgeConsole"; text: "Acknowledge manual step · unverified"; enabled: root.view.canAcknowledge; onClicked: root.controller.acknowledgeConsoleStep() }
                }
            }
            Copy { visible: root.view.method === "pi-console" && (root.view.step === 3 || root.view.step === 4) && Object.keys(root.view.recipe).length > 0 && Object.keys(root.view.consoleStage).length === 0; text: "Console instructions acknowledged. Actual installation and optional backup remain unverified."; color: root.shell.muted }

            ColumnLayout {
                Layout.fillWidth: true; spacing: 12; visible: root.view.method === "pi-console" && root.view.step === 5
                Copy { text: "Final verification is pending"; font.bold: true }
                Copy { objectName: "installVerificationPending"; text: "A plan, manual acknowledgement, successful terminal exit or completed checkpoint does not establish installation or backup success. At the fresh Pi's console verify every required local postcondition and selected optional component. Hardware qualification remains separate." }
                Repeater { model: (root.view.recipe.stages || []).filter(function(s) { return s.id === "verify" })
                    delegate: Copy { required property var modelData; text: modelData.detail || ""; color: root.shell.muted } }
                Copy { visible: root.view.fields.enable_filen; text: "For Filen, separately verify native configuration, preserved/correct account, activated service and an independently confirmed transfer to the intended cloud destination. None has been verified by this UI."; color: root.shell.muted }
                Action { objectName: "installReadLocalStatus"; text: "Read this computer's checkpoint"; enabled: !root.view.busy && !root.view.sd.locked; onClicked: root.controller.readLocalStatus() }
                Copy { objectName: "installLocalStatus"; text: "This computer only · not selected Pi health\n" + JSON.stringify(root.view.localStatus, null, 2); color: root.shell.muted }
                Action { objectName: "installReturnOverview"; text: "Return to Overview"; onClicked: root.shell.selectedPage = "Overview" }
            }
            ColumnLayout {
                Layout.fillWidth: true; spacing: 12; visible: root.view.method === "sd-card" && root.view.step > 0 && root.sdSection >= 2
                Copy { objectName: "sdCardReview"; text: "Selected card · " + root.selectedCardLabel; font.weight: Font.DemiBold }
                Copy {
                    objectName: "sdPreferencesReview"
                    visible: root.view.sd.planReady && !root.view.sd.locked
                    text: "New blank 16 GiB USB drive · " + root.view.fields.shared_folder + "\n" +
                          (root.view.fields.enable_filen ? "Filen · " + root.view.fields.filen_destination + " after sign-in" : "Filen off") +
                          "  ·  " + (root.view.fields.enable_tailscale ? "Connect Tailscale after boot" : "Tailscale off") +
                          "\nWebsite login applied on first boot."
                    color: root.style.muted
                }
                Toggle { objectName: "sdConfirmTarget"; visible: root.view.sd.planReady && !root.view.sd.locked; text: "This is my fresh test card (" + root.selectedCardLabel + "). I approve staging setup files on it."; checked: root.view.sd.targetConfirmed; enabled: root.view.sd.planReady && !root.view.busy && !root.view.sd.locked; onToggled: root.controller.confirmSdTarget(checked) }
                Toggle { objectName: "sdConsentFirstboot"; visible: root.view.sd.planReady && !root.view.sd.locked; text: "At first boot, install the verified software and dependencies, create the maintenance account and a new blank 16 GiB USB drive, then configure and test local services. Account sign-in, public access and uploads stay separate."; checked: root.view.sd.firstbootConsent; enabled: root.view.sd.planReady && !root.view.busy && !root.view.sd.locked; onToggled: root.controller.consentFirstboot(checked) }
                Copy { objectName: "sdCardTechnicalId"; visible: technicalToggle.checked; text: "Card identifier · " + root.view.sd.targetId; color: root.style.muted }
                Copy { objectName: "sdPiPackageVersion"; visible: technicalToggle.checked; text: "Pi software · " + (root.view.release.version || "Choose setup files"); color: root.style.muted }
                Copy { objectName: "sdPackageIdentity"; visible: technicalToggle.checked; text: "Expected Pi package: " + (root.view.release.filename || "Not selected") + "\nSHA256: " + root.view.releaseSha256 + " · " + (root.view.release.size || 0) + " bytes. The account software has a separate reviewed identity. " + (root.view.release.version === "0.6.0+candidate3" ? "Exact existing candidate3 (157 files) is verified and reused unchanged." : "Fresh card only. Existing installations are protected."); color: root.shell.muted }
                Copy { objectName: "sdAccountReminder"; visible: root.view.sd.planReady && technicalToggle.checked
                    text: "Your logins: laptop password authorizes this card preparation; Pi password connects Manager after boot; the new website login opens CloudStick; Filen and Tailscale keep their own accounts. No passwords appear in the installation summary."; color: root.shell.muted }
                Copy { objectName: "sdPackageState"; visible: root.view.sd.planReady && technicalToggle.checked; text: root.view.sd.packageState }
                Copy { objectName: "sdBootstrapIdentity"; visible: root.view.sd.planReady && technicalToggle.checked; text: "Separate reviewed bootstrap inventory SHA256: " + root.view.sd.bootstrapIdentity; color: root.shell.muted }
                Copy { visible: root.view.sd.planReady && technicalToggle.checked; text: "Reviewed offline staging writes"; font.bold: true }
                Repeater { model: technicalToggle.checked ? root.view.sd.offlineWrites : []
                    delegate: Copy { required property string modelData; text: "• " + modelData; color: root.shell.muted } }
                Repeater { model: technicalToggle.checked ? root.view.sd.summary : []
                    delegate: Copy { required property string modelData; text: "• " + modelData } }
                Action { id: technicalToggle; objectName: "sdTechnicalDetails"; checked: false
                    visible: root.view.sd.planReady || Object.keys(root.view.sd.receipt).length > 0
                    text: checked ? "Hide technical details" : "Technical details"
                    onClicked: checked = !checked
                }
                ScrollView {
                    id: planScroll; Layout.fillWidth: true; Layout.preferredHeight: 260
                    visible: root.view.sd.planReady && technicalToggle.checked; clip: true
                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                    TextArea { objectName: "sdExactPlan"; width: planScroll.availableWidth
                        readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap; textFormat: TextEdit.PlainText
                        text: root.view.sd.planText; color: root.shell.ink
                        background: Rectangle { color: root.shell.surface; radius: 7; border.color: root.shell.line } }
                }
                BusyIndicator { objectName: "sdBusy"; running: root.view.busy; visible: running }
                Copy {
                    objectName: "sdBootSteps"
                    visible: root.view.sd.phase === "prepared-offline"
                    text: root.view.sd.ejectStatus === "ejected" ?
                          "Remove the card and insert it into the powered-off test Pi. Leave the USB data cable unplugged, connect power, then check the Pi from Manager." :
                          "Your card is prepared. Close any files on it and eject it here before removing it."
                }
                Toggle { objectName: "sdConfirmEject"; visible: root.view.sd.phase === "prepared-offline" && root.view.sd.ejectStatus !== "ejected"
                    text: "I have closed files on " + root.selectedCardLabel + ". Unmount this exact card so I can remove it."
                    checked: root.view.sd.ejectConfirmed; enabled: !root.view.busy && root.view.sd.ejectStatus === "idle"
                    onToggled: root.controller.confirmEject(checked) }
                Copy { objectName: "sdEjectStatus"; visible: root.view.sd.phase === "prepared-offline"
                    text: root.view.sd.ejectLabel; color: root.style.muted }
                Copy { visible: root.view.sd.phase === "review-required" || root.view.sd.phase === "outcome-unknown"; text: "Keep the card and its operation record. Get recovery guidance before attempting another preparation." }
                Repeater { model: technicalToggle.checked ? root.view.sd.pending : []
                    delegate: Copy { required property string modelData; text: "Pending · " + modelData; color: root.shell.muted } }
                Copy { objectName: "sdReceipt"; visible: technicalToggle.checked && Object.keys(root.view.sd.receipt).length > 0; text: "Retained operation receipt\n" + JSON.stringify(root.view.sd.receipt, null, 2) }
            }

            Copy { objectName: "installStatus"; visible: root.advancedPackage || (root.view.step > 0 &&
                (!root.view.sd.planReady || root.view.sd.locked || technicalToggle.checked) &&
                (root.view.sd.phase !== "prepared-offline" || !["idle", "ejected"].includes(root.view.sd.ejectStatus))); text: root.view.message; color: root.shell.accent }
            Copy { visible: root.view.busy && root.view.method === "pi-console"; text: "Preparation operation pending. No device installation is running."; color: root.shell.muted }
        }
    }
            Rectangle {
                visible: footer.visible
                x: footer.x
                y: footer.y - 4
                width: footer.width
                height: 1
                color: root.style.line
            }
            RowLayout {
                id: footer
                anchors.horizontalCenter: frame.horizontalCenter; anchors.bottom: frame.bottom
                anchors.bottomMargin: 12; width: content.width; height: implicitHeight; spacing: 8
                readonly property bool cardStep: root.sdMethod && root.view.step > 0 && root.sdSection === 0
                visible: root.finishedCard || !root.view.sd.locked && (root.view.step > 0 || root.view.canNext || root.sdMethod)
                Action { objectName: "installBack"; text: "Back"; visible: root.view.step > 0 && (root.view.method !== "sd-card" || !root.view.sd.locked); enabled: root.view.step > 0 && !root.view.busy; onClicked: { if (root.view.method === "sd-card" && root.sdSection > 0) root.showSdSection(root.sdSection - 1); else root.controller.previousStep() } }
                Copy {
                    visible: root.compact && body.contentHeight > body.height + 1 && !body.atYEnd
                    text: "Scroll for more"
                    color: root.style.muted
                    font.pixelSize: root.style.secondarySize
                }
                Item { Layout.fillWidth: true }
                Action {
                    objectName: "startSdSetup"
                    text: updates.state.checkingForSetup ? "Checking online…" : "Check online"
                    visible: root.sdMethod && root.view.step === 0 && !root.view.verified
                    enabled: updates.state.canCheck && !root.view.busy
                    onClicked: updates.prepareForInstallation()
                }
                Action {
                    objectName: "sdScan"
                    text: root.view.sd.cards.length ? "Scan again" : "Find SD cards"
                    emphasis: !root.view.sd.cards.length
                    visible: footer.cardStep && !root.view.sd.inspected
                    enabled: !root.view.busy && !root.view.sd.locked
                    onClicked: root.controller.scanCards()
                }
                Action {
                    objectName: "sdInspect"
                    text: "Check card"
                    emphasis: true
                    visible: footer.cardStep && root.view.sd.cards.length > 0 && !root.view.sd.inspected
                    enabled: !!root.view.sd.targetId && !root.view.sd.needsFirstStart && !root.view.busy && !root.view.sd.locked
                    onClicked: root.controller.inspectCard()
                }
                Action {
                    objectName: "sdToSettings"
                    text: "Continue"
                    emphasis: true
                    visible: footer.cardStep && root.view.sd.inspected
                    enabled: root.view.sd.inspected && !root.view.busy && !root.view.sd.locked
                    onClicked: root.showSdSection(1)
                }
                Action {
                    objectName: "sdToReview"
                    text: "Review installation"
                    emphasis: true
                    visible: root.sdMethod && root.view.step > 0 && root.sdSection === 1
                    enabled: root.view.sd.canPlan
                    onClicked: root.showSdSection(2)
                }
                Action { objectName: "sdBuildPlan"; text: "Check preparation plan"; emphasis: !root.view.sd.planReady; visible: root.sdMethod && root.view.step > 0 && root.sdSection === 2 && !root.view.sd.locked && !root.view.sd.planReady; enabled: root.view.sd.canPlan; onClicked: root.controller.buildSdPlan() }
                Action { objectName: "sdFilenAfterBoot"; text: "Continue to startup"; emphasis: true
                    visible: root.view.sd.phase === "prepared-offline" && root.view.sd.ejectStatus === "ejected"
                    enabled: root.view.sd.ejectStatus === "ejected"
                    onClicked: root.finishOnPi() }
                Action { objectName: "sdEject"; emphasis: true; visible: root.view.sd.phase === "prepared-offline" && root.view.sd.ejectStatus !== "ejected"
                    text: root.view.sd.ejectStatus === "ejecting" ? "Ejecting…" : "Safely eject card"
                    enabled: root.view.sd.canEject; onClicked: root.controller.ejectCard() }
                Action {
                    objectName: "sdPrepare"
                    text: "Prepare card"
                    emphasis: true
                    visible: root.view.method === "sd-card" && root.view.step > 0 && root.sdSection === 2 && root.view.sd.planReady && !root.view.sd.locked
                    enabled: root.view.sd.canApply
                    onClicked: root.controller.prepareSdCard()
                }
                Action { objectName: "installNext"; text: "Continue"; emphasis: true; visible: root.view.method === "pi-console" ? root.view.step < 5 : root.view.step === 0 && root.view.canNext; enabled: root.view.canNext; onClicked: root.controller.nextStep() }
            }
    Ui.Dialog {
        id: previousInstall
        objectName: "previousInstallationReview"
        theme: root.style
        parent: Overlay.overlay
        anchors.centerIn: parent
        modal: true
        width: Math.min(540, parent.width - 40)
        title: "Previous card preparation"
        onAboutToShow: previousSafe.checked = false
        contentItem: ColumnLayout {
            spacing: 10
            Copy {
                text: root.view.sd.previousWrite === "prepared-offline" ?
                      "The previous session recorded successful card preparation. It did not record that the Pi started or that the card was ejected safely." :
                      "Manager cannot confirm the previous write. Preserve the card and record for recovery review. A new preparation remains blocked."
            }
            Copy {
                text: "If the card is in a running Pi, choose Check my Pi. If it is still in the laptop, leave it connected until you know it is safe to remove."
                color: root.style.muted
            }
            Copy {
                visible: root.view.sd.previousWrite === "prepared-offline" && !root.view.sd.canStartAnother
                text: "Card history is full. Keep your records and contact support before preparing another card."
            }
            Toggle {
                id: previousSafe
                objectName: "previousCardSafe"
                visible: root.view.sd.canStartAnother
                text: "The previous card is safely set aside. I have a different card with Raspberry Pi OS."
            }
            Action {
                objectName: "setupAnotherCard"
                visible: root.view.sd.canStartAnother
                enabled: visible && previousSafe.checked && !root.view.busy
                text: "Set up another card"
                emphasis: true
                onClicked: {
                    root.controller.beginAnotherCard(previousSafe.checked)
                    previousInstall.close()
                    root.showSdSection(0)
                }
            }
        }
        footer: RowLayout {
            Item { Layout.fillWidth: true }
            Action { text: "Close"; onClicked: previousInstall.close() }
            Action { visible: root.view.sd.previousWrite === "prepared-offline"; text: "Check my Pi"; emphasis: true; onClicked: { previousInstall.close(); root.finishOnPi() } }
        }
    }
}
