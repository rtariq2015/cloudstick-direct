import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "ui" as Ui

Rectangle {
    id: root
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
        case "prepared-offline": return "Card prepared; installation pending on Pi"
        case "review-required":
        case "outcome-unknown": return "Preparation stopped—review needed"
        default: return "Review installation"
        }
    }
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
    function finishOnPi() { root.shell.openAccountSetup() }
    onViewChanged: {
        if (lastStep !== view.step) { body.contentY = 0; lastStep = view.step }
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
    Flickable {
        id: body; objectName: "installationScroll"
        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
        anchors.bottom: footer.visible ? footer.top : parent.bottom
        clip: true; contentHeight: content.implicitHeight + 40
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
        ColumnLayout {
            id: content; x: 24; y: 20; width: body.width - 48; spacing: 14
            Copy { text: "Install CloudStick Direct"; font.pixelSize: 26; font.bold: true }
            Copy { visible: root.view.step === 0; text: "Prepare a fresh Raspberry Pi Zero 2 W. Your working CloudStick must not be reinstalled."; color: root.shell.muted }
            Action { objectName: "installResumeOnPi"; visible: root.view.step === 0; text: "Card already prepared? Finish setup on my Pi"
                enabled: !root.view.busy && root.view.sd.phase !== "applying" && root.view.sd.ejectStatus !== "ejecting"
                onClicked: root.finishOnPi() }
            Copy { visible: root.view.step === 0 && root.advancedPackage; text: "Installation method"; font.bold: true }
            Ui.Select { theme: root.style;
                objectName: "installMethod"; visible: root.view.step === 0 && root.advancedPackage; Layout.fillWidth: true; implicitHeight: 46
                model: ["SD card on this laptop (recommended)", "Existing Pi physical-console method"]
                currentIndex: root.view.method === "sd-card" ? 0 : 1
                enabled: !root.view.busy && !root.view.sd.locked
                onActivated: root.controller.setMethod(currentIndex === 0 ? "sd-card" : "pi-console")
            }
            Copy { objectName: "installStepTitle"; text: root.view.method === "sd-card" ? (root.view.step === 0 ? "1 of 5 · Download CloudStick" : (root.sdSection + 2) + " of 5 · " + ["Choose your SD card", "Your CloudStick settings", "Review and prepare", "Boot your Pi and finish setup"][root.sdSection]) : (root.view.step + 1) + " of 6 · " + root.view.steps[root.view.step]; font.pixelSize: 18; font.bold: true }

            ColumnLayout {
                Layout.fillWidth: true; spacing: 12; visible: root.view.step === 0
                ProductRelease { theme: root.style; installation: true }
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
                Copy { objectName: "installDeviceResult"; text: root.managerBridge.state.result; color: root.shell.muted; font.pixelSize: 14 }
                Toggle { objectName: "installFreshReviewed"; text: "I reviewed the selected device and compatibility result for this fresh Pi. This acknowledgement is not a passed check or installation approval."; checked: root.view.freshReviewed; enabled: !root.view.busy && !root.view.sd.locked; onToggled: root.controller.reviewFreshDevice(checked) }
                Copy { text: "The protected installer will check the actual local device again. Stop if it is the working CloudStick, not fresh, unsupported, or USB is attached."; color: root.shell.muted }
            }

            RowLayout {
                Layout.fillWidth: true; visible: root.view.method === "sd-card" && root.view.step > 0
                Repeater { model: ["SD card", "Settings", "Prepare", "Boot Pi"]
                    delegate: Action {
                        required property string modelData
                        required property int index
                        text: modelData; emphasis: root.sdSection === index
                        enabled: !root.view.busy && (root.view.sd.locked ? index >= 2 :
                            index === 0 || (index === 1 && root.view.sd.inspected) || (index === 2 && root.view.sd.canPlan))
                        onClicked: root.showSdSection(index)
                    }
                }
            }
            ColumnLayout {
                Layout.fillWidth: true; spacing: 12
                visible: root.view.method === "sd-card" && root.view.step > 0 && root.sdSection === 0
                Copy { text: "Prepare the test SD card on this laptop"; font.pixelSize: 20; font.bold: true }
                Copy { text: "Shut down the initially set-up test Pi and move only its SD card to this Linux laptop. Existing Pi login, SSH and Wi-Fi are preserved. Do not select your working CloudStick or laptop disk. Nothing scans or connects automatically."; color: root.shell.muted }
                Action { objectName: "sdScan"; text: "Scan cards (metadata only)"; enabled: !root.view.busy && !root.view.sd.locked; onClicked: root.controller.scanCards() }
                Ui.Select { theme: root.style;
                    objectName: "sdCards"; Layout.fillWidth: true; implicitHeight: 44
                    model: root.view.sd.cards.map(function(c) { return c.label + " · " + c.id })
                    currentIndex: root.view.sd.cards.findIndex(function(c) { return c.id === root.view.sd.targetId })
                    displayText: currentIndex < 0 ? "Choose a test card · model / capacity / identifier" : currentText
                    enabled: !root.view.busy && !root.view.sd.locked
                    onActivated: root.controller.selectCard(root.view.sd.cards[currentIndex].id)
                }
                Copy { objectName: "sdAdministratorAccess"; text: "Checking the card, reviewing the installation and writing the card may each ask for the LAPTOP administrator password for authentication, not the Pi or website password. Checking and reviewing do not write to the card. Cancelling leaves that action incomplete. Scanning and selecting a card do not ask for administrator access."; color: root.shell.muted }
                Action { objectName: "sdInspect"; text: "Check SD card (administrator)"; enabled: root.view.sd.targetId !== "" && !root.view.busy && !root.view.sd.locked; onClicked: root.controller.inspectCard() }
                Repeater { model: root.view.sd.checks
                    delegate: Copy { required property var modelData; text: (modelData.ok ? "PASS · " : "BLOCKED · ") + modelData.name + ": " + modelData.detail } }
                Copy { objectName: "sdMissingPackages"; visible: root.view.sd.missingPackages.length > 0; text: "Missing Pi dependencies: " + root.view.sd.missingPackages.join(", ") + ". Pending consented one-use first-boot completion. Nothing is installed by this check; running services remain unverified." }
                Copy { objectName: "sdBlockedHelp"; visible: root.view.sd.checks.length > 0 && !root.view.sd.inspected
                    text: "This card needs review before you can continue. Nothing was written. Do not erase existing CloudStick files or format the card to get past this check; use the check details above for recovery guidance." }
                Action { objectName: "sdToSettings"; text: "Continue to settings"
                    enabled: root.view.sd.inspected && !root.view.busy && !root.view.sd.locked
                    onClicked: root.showSdSection(1) }
            }
            ColumnLayout {
                Layout.fillWidth: true; spacing: 12
                visible: root.view.method === "sd-card" && root.view.step > 0 && root.sdSection === 1
                Copy { text: "Create your website login"; font.pixelSize: 19; font.bold: true }
                Copy { text: "Choose a website login and a different password for maintenance. Save both in your password manager; CloudStick cannot show them later. These are separate from your Pi and cloud accounts."; color: root.shell.muted }
                Secret { id: sdUsername; objectName: "sdUsername"; Layout.fillWidth: true; implicitHeight: 44; echoMode: TextInput.Password; placeholderText: "New website username"; enabled: !root.view.busy && !root.view.sd.locked; onTextEdited: root.controller.credentialsEdited() }
                Secret { id: sdPassword; objectName: "sdPassword"; Layout.fillWidth: true; implicitHeight: 44; echoMode: TextInput.Password; placeholderText: "New website password"; enabled: !root.view.busy && !root.view.sd.locked; onTextEdited: root.controller.credentialsEdited() }
                Secret { id: sdMaintenance; objectName: "sdMaintenance"; Layout.fillWidth: true; implicitHeight: 44; echoMode: TextInput.Password; placeholderText: "Different password for maintenance / repairs"; enabled: !root.view.busy && !root.view.sd.locked; onTextEdited: root.controller.credentialsEdited() }
                Action { objectName: "sdHashCredentials"; text: root.view.sd.credentialsReady ? "Local credentials ready" : "Save website login for this installation"; enabled: !root.view.busy && !root.view.sd.locked && sdUsername.text.length > 0 && sdPassword.text.length > 0 && sdMaintenance.text.length > 0; onClicked: root.controller.submitCredentials(sdUsername.text, sdPassword.text, sdMaintenance.text) }
                Copy { text: "Preferences below apply directly to the selected test card. Filen destination is a preference only; use a separate test destination. Account sign-in, backup activation/transfer and public Funnel are separate approvals after boot."; color: root.shell.muted }
            }

            ColumnLayout {
                Layout.fillWidth: true; spacing: 12; visible: (root.view.method === "pi-console" && root.view.step === 2) || (root.view.method === "sd-card" && root.view.step > 0 && root.sdSection === 1)
                Copy { text: "USB, website and core"; font.bold: true }
                Copy { text: "Device label · descriptive only; set hostname in Raspberry Pi Imager" }
                Input { objectName: "installDeviceLabel"; field: "device_label" }
                Copy { text: "Virtual USB capacity · fixed 16 GiB using the accepted installer" }
                Copy { text: "Folder on your virtual USB drive · one folder name" }
                Input { objectName: "installFolder"; field: "shared_folder" }
                Copy { visible: root.view.method === "pi-console"; text: "Website username and two distinct passwords are entered only at the protected fresh-Pi console. This page never receives or stores them. Core setup retains the existing dependency and device safeguards."; color: root.shell.muted }
                Toggle { objectName: "installTailscale"; text: root.view.method === "sd-card" ? "Set up remote access with Tailscale after boot" : "Include Tailscale account connection / public website setup"; checked: root.view.fields.enable_tailscale; enabled: !root.view.busy && !root.view.sd.locked; onToggled: root.controller.setField("enable_tailscale", checked) }
                Copy { text: "Tailscale client remains a core prerequisite. Account connection and public Funnel activation require their existing separate approvals."; color: root.shell.muted }
                Copy { text: "Operating environment" }
                Copy { objectName: "sdPreserveMode"; visible: root.view.method === "sd-card"; text: "Keep the Pi’s current desktop/headless setup" }
                Ui.Select { theme: root.style; objectName: "installOperatingMode"; visible: root.view.method !== "sd-card"; Layout.fillWidth: true; implicitHeight: 44
                    model: root.view.method === "sd-card" ? ["preserve"] : ["preserve", "headless", "desktop"]; enabled: !root.view.busy && !root.view.sd.locked
                    currentIndex: model.indexOf(root.view.fields.operating_mode)
                    onActivated: root.controller.setField("operating_mode", currentText) }
                Copy { text: root.view.method === "sd-card" ? "The card keeps its existing desktop or headless startup, Wi-Fi and SSH settings. This installation does not switch between desktop and headless." : "Preserve keeps the current boot target. Desktop requires an existing desktop; no desktop packages are installed. Configure Wi-Fi in Imager or the fresh Pi's existing NetworkManager tools."; color: root.shell.muted }
                Toggle { objectName: "installFilen"; text: root.view.method === "sd-card" ? "Set up automatic Filen backup after boot" : "Include native Pi Filen automatic backup"; checked: root.view.fields.enable_filen; enabled: !root.view.busy && !root.view.sd.locked; onToggled: root.controller.setField("enable_filen", checked) }
                Copy { visible: root.view.fields.enable_filen; text: "Private folder in your Filen account · use a separate folder for this Pi" }
                Input { objectName: "installFilenDestination"; field: "filen_destination"; visible: root.view.fields.enable_filen; enabled: root.view.fields.enable_filen && !root.view.busy }
                Copy { visible: root.view.fields.enable_filen; text: "The Pi backs up the whole virtual USB drive independently of the website. After boot, use Connect Filen on your laptop, confirm the correct account and folder, then approve Enable Filen backup. Choosing a folder here does not create it or start uploads."; color: root.shell.muted }
            }

            Action { objectName: "sdToReview"; text: root.view.sd.credentialsReady ? "Continue to review" : "Save the website login above to continue"
                visible: root.view.method === "sd-card" && root.view.step > 0 && root.sdSection === 1
                enabled: root.view.sd.canPlan; onClicked: root.showSdSection(2) }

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
                Action { objectName: "sdBuildPlan"; text: "Review installation"; visible: !root.view.sd.locked; enabled: root.view.sd.canPlan; onClicked: root.controller.buildSdPlan() }
                Copy { objectName: "sdPhaseHeading"; text: root.sdHeading; font.pixelSize: 20; font.bold: true }
                Copy { objectName: "sdCardReview"; text: "Selected card: " + root.selectedCardLabel + "\nCard identifier: " + root.view.sd.targetId }
                Copy { objectName: "sdPiPackageVersion"; text: "Pi software: 0.6.0+candidate3. The laptop Manager has a separate version; these do not need to match."; color: root.shell.muted }
                Copy { objectName: "sdPreferencesReview"; visible: root.view.sd.planReady
                    text: "Local website: salted credential hashes prepared; account setup pending on Pi.\nShared folder: " + root.view.fields.shared_folder
                        + "\nOn Pi boot: create a NEW blank 16 GiB virtual USB image and locked maintenance account, then configure local services. Existing images are never replaced; conflicting state stops for review."
                        + "\nKeep the Pi’s current desktop/headless setup, Wi-Fi and SSH."
                        + "\nFilen backup: " + (root.view.fields.enable_filen ? "requested for " + root.view.fields.filen_destination + "; sign-in and activation pending" : "not requested")
                        + "\nTailscale: " + (root.view.fields.enable_tailscale ? "requested; sign-in and public access pending" : "not requested")
                        + "\nAfter boot: native package/dependency setup and hardware, local USB and website checks remain pending. Account sign-in, cloud transfers and public access need separate explicit steps and approvals." }
                Copy { objectName: "sdPackageIdentity"; visible: technicalToggle.checked; text: "Expected Pi package: cloudstick-installer 0.6.0+candidate3 · 348340 bytes\nSHA256: cc2dd652efc6b19125027bbf8ffcb8e83d1b188ddcf0d3359d419988c228e791\nOnly these admitted Pi bytes can be prepared. The updated laptop Manager/helper has a separate reviewed identity. Exact existing candidate3 (157 files) is verified and reused unchanged; absent candidate3 is installed natively on Pi. Changed or partial installations stop for review."; color: root.shell.muted }
                Copy { objectName: "sdAccountReminder"; visible: root.view.sd.planReady
                    text: "Your logins: laptop password authorizes this card preparation; Pi password connects Manager after boot; the new website login opens CloudStick; Filen and Tailscale keep their own accounts. No passwords appear in the installation summary."; color: root.shell.muted }
                Copy { objectName: "sdPackageState"; visible: root.view.sd.planReady; text: root.view.sd.packageState }
                Copy { objectName: "sdBootstrapIdentity"; visible: root.view.sd.planReady && technicalToggle.checked; text: "Separate reviewed bootstrap inventory SHA256: " + root.view.sd.bootstrapIdentity; color: root.shell.muted }
                Copy { visible: root.view.sd.planReady && technicalToggle.checked; text: "Reviewed offline staging writes"; font.bold: true }
                Repeater { model: technicalToggle.checked ? root.view.sd.offlineWrites : []
                    delegate: Copy { required property string modelData; text: "• " + modelData; color: root.shell.muted } }
                Repeater { model: root.view.sd.summary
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
                Toggle { objectName: "sdConfirmTarget"; text: "I confirm the selected TEST card " + root.selectedCardLabel + " (identifier: " + root.view.sd.targetId + ") for the reviewed offline staging writes. This is not my working card; image and account creation happen on Pi boot."; checked: root.view.sd.targetConfirmed; enabled: root.view.sd.planReady && !root.view.busy && !root.view.sd.locked; onToggled: root.controller.confirmSdTarget(checked) }
                Toggle { objectName: "sdConsentFirstboot"; text: "When this card first boots, I allow the reviewed bootstrap once to verify/reuse the accepted Pi core or natively install it if absent, install required software dependencies, create the maintenance account and NEW blank 16 GiB storage image, configure services and check hardware, local USB and website. If included in this reviewed plan, then install the matching account runtime using Debian's package manager. This does not allow account sign-in, cloud transfers or public website exposure (Funnel); those need separate explicit approval."; checked: root.view.sd.firstbootConsent; enabled: root.view.sd.planReady && !root.view.busy && !root.view.sd.locked; onToggled: root.controller.consentFirstboot(checked) }
                Action { objectName: "sdPrepare"; text: "Prepare card for Pi installation"; enabled: root.view.sd.canApply; onClicked: root.controller.prepareSdCard() }
                BusyIndicator { objectName: "sdBusy"; running: root.view.busy; visible: running }
                Copy { visible: root.view.sd.phase === "applying"; text: "Administrator operation running · awaiting verified result. Keep Manager open and the card connected. Staging admitted inputs only; Pi installation has not started. No percentage or transfer speed is available." }
                Copy { visible: root.view.sd.phase === "prepared-offline"; text: root.view.sd.ejectStatus === "ejected" ? "Card prepared; installation pending on Pi. Card ejected. Remove it and insert it into the powered-off test Pi, detach USB data, then boot. First-boot setup, hardware, website and account checks remain pending." : "Card prepared; installation pending on Pi. Safely eject it from the laptop, reinsert it into the powered-off test Pi, detach the USB data cable and boot to finish setup and checks. Running Pi, hardware, local USB and website success are not yet verified. Filen account sign-in, destination validation, activation and independent backup verification remain pending. Current Pi health is unknown." }
                Copy { objectName: "sdBootSteps"; visible: root.view.sd.phase === "prepared-offline"
                    text: "1. Safely eject below, then put the card in your powered-off test Pi.\n2. Connect power and Wi-Fi; keep the USB data cable disconnected during setup.\n3. Let the Pi finish its one-time installation. A desktop alone does not prove completion.\n4. Return here to connect accounts and check the installation from your laptop." }
                Action { objectName: "sdFilenAfterBoot"; text: "Finish setup on my Pi · accounts and checks"
                    visible: root.view.sd.phase === "prepared-offline"
                    enabled: root.view.sd.ejectStatus === "ejected"
                    onClicked: root.finishOnPi() }
                Toggle { objectName: "sdConfirmEject"; visible: root.view.sd.phase === "prepared-offline"
                    text: "I have closed files on " + root.selectedCardLabel + ". Unmount this exact card so I can remove it."
                    checked: root.view.sd.ejectConfirmed; enabled: !root.view.busy && root.view.sd.ejectStatus === "idle"
                    onToggled: root.controller.confirmEject(checked) }
                Action { objectName: "sdEject"; visible: root.view.sd.phase === "prepared-offline"
                    text: root.view.sd.ejectStatus === "ejected" ? "Card ejected" : "Safely eject selected card"
                    enabled: root.view.sd.canEject; onClicked: root.controller.ejectCard() }
                Copy { objectName: "sdEjectStatus"; visible: root.view.sd.phase === "prepared-offline"
                    text: "Eject: " + root.view.sd.ejectLabel + " · Pi boot, hardware, website and account verification remain pending." }
                Copy { visible: root.view.sd.phase === "review-required" || root.view.sd.phase === "outcome-unknown"; text: "REVIEW REQUIRED · Do not retry. Preserve the receipt. Obtain reviewed recovery guidance before further card action." }
                Repeater { model: root.view.sd.pending
                    delegate: Copy { required property string modelData; text: "Pending · " + modelData; color: root.shell.muted } }
                Copy { objectName: "sdReceipt"; visible: technicalToggle.checked && Object.keys(root.view.sd.receipt).length > 0; text: "Retained operation receipt\n" + JSON.stringify(root.view.sd.receipt, null, 2) }
            }

            Copy { objectName: "installStatus"; text: root.view.message; color: root.shell.accent }
            Copy { visible: root.view.busy && root.view.method === "pi-console"; text: "Preparation operation pending. No device installation is running."; color: root.shell.muted }
        }
    }
            RowLayout {
                id: footer
                anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
                anchors.margins: 24; height: implicitHeight; spacing: 12
                Action { objectName: "installBack"; text: "Back"; visible: root.view.method !== "sd-card" || !root.view.sd.locked; enabled: root.view.step > 0 && !root.view.busy; onClicked: { if (root.view.method === "sd-card" && root.sdSection > 0) root.showSdSection(root.sdSection - 1); else root.controller.previousStep() } }
                Item { Layout.fillWidth: true }
                Action { objectName: "installNext"; text: "Continue"; emphasis: true; visible: root.view.method === "pi-console" ? root.view.step < 5 : root.view.step === 0; enabled: root.view.canNext; onClicked: root.controller.nextStep() }
            }
}
