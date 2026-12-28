import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "ui" as Ui
import QtWebEngine
import QtWebChannel

Rectangle {
    id: workspace
    objectName: "terminalWorkspace"
    required property var shell
    required property var controller
    required property var names
    readonly property bool compact: height < 650
    Ui.Theme { id: fallbackTheme; dark: workspace.shell.dark }
    readonly property var style: workspace.shell.designTheme || fallbackTheme
    color: shell.bg
    property bool setupGuide: false
    property bool advancedConnection: false
    property bool showSessionDetails: false
    readonly property bool guidedSession: current !== null && current.state.guided
    readonly property bool graphicalSession: current !== null && current.state.graphical
    readonly property string accountPhase: graphicalSession ? current.state.accountPhase : ""
    onAccountPhaseChanged: if (accountPhase !== "administrator") piAdministratorPassword.clear()
    onCurrentChanged: piAdministratorPassword.clear()
    readonly property bool operationOpen: guidedSession && !current.state.canReconnect && !current.state.revoked
    readonly property bool allowAccountAction: device !== "" && controller.state.available && !controller.state.accountBusy
    function openSetup(name, authentication, requestedRoute) {
        setupGuide = true
        workspace.route = requestedRoute === "tailscale" ? "tailscale" : "local"
        advancedConnection = false
        showSessionDetails = false
        // An unknown target must not silently choose the first registered Pi.
        deviceChoice.currentIndex = workspace.names.indexOf(name)
        if (workspace.controller.state.authChoices.indexOf(authentication) >= 0)
            workspace.authentication = authentication
    }
    property int activeSession: 0
    readonly property string device: deviceChoice.currentText
    property string route: "local"
    property string authentication: controller.state.authChoices[0]
    readonly property var panes: controller.sessions
    readonly property var current: activeSession >= 0 && activeSession < panes.length ? panes[activeSession] : null
    function requestAccount(kind, backup) {
        if (!allowAccountAction) return
        filenConsent.device = workspace.device
        filenConsent.route = workspace.route
        filenConsent.authentication = workspace.authentication
        filenConsent.kind = kind
        filenConsent.graphical = workspace.setupGuide
        filenConsent.backup = backup
        filenConsent.open()
    }
    function focusTerminal() {
        const item = views.itemAt(activeSession)
        if (item && visible && !graphicalSession && (!setupGuide || operationOpen)) item.focusTerminal()
    }
    onActiveSessionChanged: focusTerminal()
    onPanesChanged: if (activeSession >= panes.length) activeSession = Math.max(0, panes.length - 1)

    component Caption: Ui.Body { theme: workspace.style }
    component Action: Ui.Button { theme: workspace.style; property bool selected: false; emphasis: selected }
    ColumnLayout {
        anchors.fill: parent; anchors.margins: workspace.compact ? 10 : workspace.width < 750 ? 14 : 24; spacing: workspace.compact ? 5 : 9
        ScrollView {
            id: accountScroll; Layout.fillWidth: true; clip: true
            Layout.maximumWidth: workspace.setupGuide ? 800 : Number.POSITIVE_INFINITY
            visible: !workspace.setupGuide || !workspace.graphicalSession || !workspace.operationOpen
            Layout.preferredHeight: Math.min(accountControls.implicitHeight, workspace.height * (workspace.panes.length ? 0.45 : 0.9))
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ColumnLayout {
                id: accountControls; width: accountScroll.availableWidth; spacing: workspace.compact ? 5 : 9
        Ui.PageHeader { theme: workspace.style; title: workspace.setupGuide ? "Connect your accounts" : "Terminal" }
        Caption {
            Layout.fillWidth: true; visible: !workspace.setupGuide
            text: "Interactive shell. Commands can change the device."
            color: workspace.shell.muted
        }
        Caption { objectName: "accountSetupGuide"; Layout.fillWidth: true; visible: workspace.setupGuide && !workspace.guidedSession
            text: "Choose the CloudStick you want to set up." }
        Action { objectName: "accountSetupDevices"; visible: workspace.setupGuide && !workspace.guidedSession; text: "Find and verify my device"; enabled: !workspace.operationOpen; onClicked: workspace.shell.selectedPage = "Devices" }
        Caption { objectName: "accountUsbHelp"; Layout.fillWidth: true; visible: workspace.setupGuide && !workspace.guidedSession
            text: "Safely eject the USB drive and unplug the Pi’s USB data cable. Leave the Pi powered and connected to your network." }
        RowLayout {
            Layout.fillWidth: true; spacing: 7
            Ui.Select { theme: workspace.style;
                id: deviceChoice; objectName: "terminalDevice"; Layout.fillWidth: true; Layout.minimumWidth: 100
                model: workspace.names
                enabled: count > 0
                displayText: currentIndex < 0 ? "Choose a saved device" : currentText
                Accessible.name: "Terminal device"
            }
            Ui.Select { theme: workspace.style;
                objectName: "terminalRoute"
                visible: !workspace.setupGuide || workspace.advancedConnection
                model: ["local", "tailscale"]; Accessible.name: "Explicit terminal route"
                Layout.preferredWidth: 110
                onActivated: workspace.route = currentText
            }
            Ui.Select { theme: workspace.style;
                objectName: "terminalAuthentication"
                visible: !workspace.setupGuide || workspace.advancedConnection
                model: workspace.controller.state.authChoices
                currentIndex: model.indexOf(workspace.authentication)
                Accessible.name: "Terminal authentication"
                Layout.preferredWidth: workspace.width < 750 ? 170 : 240
                onActivated: workspace.authentication = currentText
            }
            Action {
                objectName: "terminalConnect"; text: "Connect"
                visible: !workspace.setupGuide
                enabled: workspace.device !== "" && workspace.controller.state.available
                onClicked: {
                    workspace.controller.connectDevice(workspace.device, workspace.route, workspace.authentication)
                    workspace.activeSession = Math.max(0, workspace.panes.length - 1)
                    workspace.focusTerminal()
                }
            }
        }
        Action {
            objectName: "accountConnectionDetails"
            visible: workspace.setupGuide
            quiet: true
            text: workspace.advancedConnection ? "Hide connection settings" : "Advanced connection settings"
            onClicked: workspace.advancedConnection = !workspace.advancedConnection
        }
        Ui.AccountCard {
            theme: workspace.style
            visible: workspace.setupGuide
            kind: "Devices"
            title: "Tailscale"
            description: "Secure remote access. Sign in in your laptop browser."
            Action {
                objectName: "terminalTailscaleSignIn"
                text: "Connect Tailscale"
                selected: workspace.setupGuide
                enabled: workspace.allowAccountAction
                onClicked: workspace.requestAccount("tailscale", false)
            }
        }
        Ui.AccountCard {
            theme: workspace.style
            visible: workspace.setupGuide
            kind: "Backup"
            title: "Filen"
            description: "Filen uses protected sign-in prompts. Review the private folder before approving uploads."
            Action {
                objectName: "terminalFilenSignIn"
                text: "Connect Filen"
                selected: workspace.setupGuide
                enabled: workspace.allowAccountAction
                onClicked: workspace.requestAccount("filen", false)
            }
            Action {
                objectName: "terminalFilenFolder"; text: "Review private folder"
                enabled: workspace.allowAccountAction
                onClicked: workspace.requestAccount("folder", false)
            }
            Action {
                objectName: "terminalFilenBackup"; text: "Enable backup…"
                enabled: workspace.allowAccountAction
                onClicked: workspace.requestAccount("filen", true)
            }
        }
        Ui.AccountCard {
            theme: workspace.style
            visible: workspace.setupGuide
            kind: "Overview"
            title: "Public website"
            description: "Optional public HTTPS access requires separate approval."
            Action {
                objectName: "terminalPublicWebsite"; text: "Review public access"
                enabled: workspace.allowAccountAction
                onClicked: workspace.requestAccount("public", false)
            }
        }
        Caption { Layout.fillWidth: true; text: workspace.controller.state.message; visible: !workspace.setupGuide ? true : !text.startsWith("Interactive account shell."); color: workspace.shell.muted }
            }
        }
        Item { Layout.fillHeight: true; visible: workspace.setupGuide && workspace.panes.length === 0 }
        ScrollView {
            Layout.fillWidth: true; Layout.preferredHeight: workspace.panes.length ? 38 : 0
            visible: workspace.panes.length > 0
            contentWidth: tabs.implicitWidth; contentHeight: 36
            ScrollBar.vertical.policy: ScrollBar.AlwaysOff
            Row {
                id: tabs; spacing: 6
                Repeater {
                    model: workspace.controller.model
                    delegate: Action {
                        required property var modelData
                        required property int index
                        text: (index + 1) + " · " + modelData.state.name + " · " + modelData.state.route
                        selected: workspace.activeSession === index
                        onClicked: { workspace.activeSession = index; workspace.focusTerminal() }
                    }
                }
            }
        }
        Caption {
            Layout.fillWidth: true; visible: workspace.current !== null && (!workspace.setupGuide || workspace.showSessionDetails)
            text: workspace.current ? workspace.current.state.name + " · " + workspace.current.state.identity + " · " + workspace.current.state.route + " · " + workspace.current.state.authentication : ""
            font.weight: Font.DemiBold
            Accessible.description: workspace.current ? "Pinned host fingerprint " + workspace.current.state.fingerprint : ""
            ToolTip.visible: identityHover.hovered
            ToolTip.text: workspace.current ? "Pinned host fingerprint: " + workspace.current.state.fingerprint : ""
            HoverHandler { id: identityHover }
        }
        Caption {
            Layout.fillWidth: true; visible: workspace.current !== null && (!workspace.setupGuide || workspace.showSessionDetails)
            text: workspace.current ? workspace.current.state.status.toUpperCase() + " · authentication " + workspace.current.state.evidence + " · " + workspace.current.state.detail : ""
            color: workspace.current && workspace.current.state.status === "error" ? (workspace.shell.dark ? "#ff9b9b" : "#a32635") : workspace.shell.muted
        }
        Caption {
            Layout.fillWidth: true; visible: workspace.setupGuide && workspace.guidedSession
            font.weight: Font.DemiBold
            text: workspace.guidedSession ? workspace.current.state.name + " · " + workspace.current.state.route : ""
        }
        Caption {
            Layout.fillWidth: true; visible: workspace.setupGuide && workspace.guidedSession
            text: !workspace.guidedSession ? ""
                : workspace.accountPhase === "review" ? "CloudStick could not verify setup. Run diagnostics before you try again."
                : workspace.accountPhase === "finished" ? "The helper finished. Run diagnostics to verify the connection."
                : workspace.accountPhase === "helper-finished" ? "The Pi is finishing the setup session."
                : workspace.accountPhase === "administrator" ? "Approve on the Pi with its administrator password."
                : workspace.accountPhase === "confirm" ? "The Pi is ready to connect. Review the device and approve below."
                : workspace.accountPhase === "confirm-public" ? "Publish " + workspace.current.state.approvalSubject
                    + " on the internet? Website sign-in will still be required."
                : workspace.accountPhase === "publishing" ? "Configuring public HTTPS and checking the password prompt."
                : workspace.current.state.browserSignIn ? "Tailscale is waiting for you to sign in."
                : workspace.current.state.browserOpened ? "Finish signing in in your browser, then return here."
                : workspace.graphicalSession ? "Waiting for the Pi to respond."
                : workspace.operationOpen ? "Follow the device prompts here. For administrator approval, use the Pi password."
                : "The session ended. Run diagnostics to check this CloudStick."
        }
        RowLayout {
            id: adminForm
            Layout.fillWidth: true
            visible: workspace.setupGuide && workspace.accountPhase === "administrator"
            function submit() {
                if (!visible || piAdministratorPassword.tooLong || !piAdministratorPassword.text) return
                const password = piAdministratorPassword.text
                piAdministratorPassword.clear()
                workspace.current.submitPiAdministrator(password)
            }
            Ui.AdminInput {
                id: piAdministratorPassword
                objectName: "piAdministratorPassword"
                theme: workspace.style
                Layout.fillWidth: true
                placeholderText: "Pi administrator password"
                Accessible.name: "Pi administrator password"
                echoMode: TextInput.Password
                inputMethodHints: Qt.ImhHiddenText | Qt.ImhNoPredictiveText | Qt.ImhSensitiveData
                onAccepted: adminForm.submit()
            }
            Action {
                objectName: "submitPiAdministrator"
                text: "Authorize"
                emphasis: true
                enabled: piAdministratorPassword.text.length > 0 && !piAdministratorPassword.tooLong
                onClicked: adminForm.submit()
            }
        }
        Ui.Body {
            theme: workspace.style
            Layout.fillWidth: true
            visible: piAdministratorPassword.visible && !!text
            color: piAdministratorPassword.tooLong ? theme.danger : theme.warning
            text: piAdministratorPassword.warning
        }
        Flow {
            Layout.fillWidth: true; spacing: 6; visible: workspace.setupGuide && workspace.guidedSession
            Action {
                objectName: "confirmGraphicalTailscale"
                text: "Connect this CloudStick"
                emphasis: true
                visible: workspace.accountPhase === "confirm"
                onClicked: workspace.current.approveGraphicalConnection()
            }
            Action {
                objectName: "confirmGraphicalPublication"
                text: "Publish password-protected website"
                emphasis: true
                visible: workspace.accountPhase === "confirm-public"
                onClicked: workspace.current.approveGraphicalPublication()
            }
            Action {
                objectName: "openTailscaleBrowser"; text: "Open Tailscale sign-in"; emphasis: true
                visible: workspace.guidedSession && workspace.current.state.browserSignIn
                onClicked: workspace.current.openBrowserSignIn()
            }
            Action {
                text: "Cancel session"; visible: workspace.operationOpen
                onClicked: workspace.current.disconnectSession()
            }
            Action {
                objectName: "verifyGuidedSetup"; text: "Run diagnostics"
                visible: workspace.guidedSession && workspace.current.state.canReconnect
                onClicked: workspace.controller.verifyGuidedSetup(workspace.activeSession)
            }
            Action {
                text: workspace.showSessionDetails ? "Hide advanced details" : "Advanced details"
                onClicked: workspace.showSessionDetails = !workspace.showSessionDetails
            }
            Action {
                text: "Close session"; visible: !workspace.operationOpen
                onClicked: workspace.controller.closeTab(workspace.activeSession)
            }
        }
        Flow {
            Layout.fillWidth: true; spacing: 6; visible: workspace.current !== null && !workspace.graphicalSession && (!workspace.setupGuide || workspace.showSessionDetails)
            Action { text: "Disconnect"; enabled: workspace.current && !workspace.current.state.revoked; onClicked: workspace.current.disconnectSession() }
            Action { text: "Reconnect"; enabled: workspace.current && workspace.current.state.revoked && workspace.current.state.canReconnect; onClicked: workspace.controller.reconnect(workspace.activeSession) }
            Action { text: "Close tab"; onClicked: workspace.controller.closeTab(workspace.activeSession) }
            Action { text: "Copy"; enabled: workspace.current && !workspace.current.state.revoked; onClicked: { workspace.current.copy(); workspace.focusTerminal() } }
            Action { text: "Paste"; enabled: workspace.current && !workspace.current.state.revoked; onClicked: { workspace.current.paste(); workspace.focusTerminal() } }
            Action { text: "Clear scrollback"; enabled: workspace.current && !workspace.current.state.revoked; onClicked: { workspace.current.clearScrollback(); workspace.focusTerminal() } }
        }
        Rectangle {
            Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 100
            visible: !workspace.graphicalSession && (!workspace.setupGuide || workspace.showSessionDetails
                || (workspace.operationOpen && !workspace.current.state.browserSignIn && !workspace.current.state.browserOpened))
            color: workspace.shell.surface; border.color: workspace.shell.line; radius: 8
            Caption {
                anchors.centerIn: parent; width: parent.width - 48
                horizontalAlignment: Text.AlignHCenter; visible: workspace.panes.length === 0
                text: workspace.setupGuide ? "Select an account action to begin." : "Your shell workspace is ready\nChoose a device, route and sign-in method, then Connect.\nNo connection starts automatically."
                color: workspace.shell.muted
            }
            Repeater {
                id: views
                model: workspace.controller.model
                delegate: Item {
                    id: paneView
                    required property var modelData
                    required property int index
                    anchors.fill: parent; anchors.margins: 1
                    visible: workspace.activeSession === index
                    function focusTerminal() { web.forceActiveFocus() }
                    QtObject {
                        id: terminalBridge
                        WebChannel.id: "terminal"
                        readonly property string generation: paneView.modelData.nativeProxy.generation
                        signal frame(string token, int sequence, string encoded)
                        signal command(string token, string action, string value)
                        function ready(token: string) { paneView.modelData.nativeProxy.ready(token) }
                        function input(token: string, encoded: string) { paneView.modelData.nativeProxy.input(token, encoded) }
                        function resize(token: string, cols: int, rows: int) { paneView.modelData.nativeProxy.resize(token, cols, rows) }
                        function acknowledge(token: string, sequence: int) { paneView.modelData.nativeProxy.acknowledge(token, sequence) }
                        function copySelection(token: string, nonce: string, text: string) { paneView.modelData.nativeProxy.copySelection(token, nonce, text) }
                    }
                    Connections {
                        target: paneView.modelData.nativeProxy
                        function onFrame(token, sequence, encoded) { terminalBridge.frame(token, sequence, encoded) }
                        function onCommand(token, action, value) { terminalBridge.command(token, action, value) }
                    }
                    WebChannel {
                        id: terminalChannel
                        registeredObjects: [terminalBridge]
                    }
                    WebEngineView {
                        id: web
                        objectName: "terminalWebView"
                        Component.onCompleted: paneView.modelData.attachRenderer(web)
                        anchors.fill: parent
                        profile: paneView.modelData.profile
                        webChannel: terminalChannel
                        url: paneView.modelData.url
                        settings.localContentCanAccessRemoteUrls: false
                        settings.localContentCanAccessFileUrls: false
                        settings.javascriptCanAccessClipboard: false
                        settings.javascriptCanPaste: false
                        settings.javascriptCanOpenWindows: false
                        settings.fullScreenSupportEnabled: false
                        settings.screenCaptureEnabled: false
                        settings.pluginsEnabled: false
                        settings.pdfViewerEnabled: false
                        settings.errorPageEnabled: false
                        settings.navigateOnDropEnabled: false
                        onNavigationRequested: request => {
                            if (request.url.toString() !== paneView.modelData.url) request.reject()
                        }
                        onNewWindowRequested: request => {}
                        onPermissionRequested: permission => permission.deny()
                        onFileDialogRequested: request => { request.accepted = true; request.dialogReject() }
                        onJavaScriptDialogRequested: request => { request.accepted = true; request.dialogReject() }
                        onContextMenuRequested: request => request.accepted = true
                        onFullScreenRequested: request => request.reject()
                        onCertificateError: error => error.rejectCertificate()
                        onRenderProcessTerminated: paneView.modelData.rendererFailed()
                        onLoadingChanged: info => {
                            if (info.status === WebEngineView.LoadFailedStatus) paneView.modelData.rendererFailed()
                        }
                    }
                }
            }
        }
        Item { Layout.fillHeight: true; visible: workspace.setupGuide && workspace.graphicalSession }
        Flow {
            Layout.fillWidth: true; spacing: 5; visible: workspace.current !== null && !workspace.graphicalSession && (!workspace.setupGuide || workspace.showSessionDetails)
            Repeater {
                model: ["Esc", "Tab", "Ctrl+C", "Up", "Down", "Left", "Right"]
                delegate: Action {
                    required property string modelData
                    text: modelData; enabled: workspace.current && !workspace.current.state.revoked
                    onClicked: { workspace.current.touchKey(modelData); workspace.focusTerminal() }
                }
            }
        }
    }
    Ui.Dialog { theme: workspace.style;
        id: filenConsent; objectName: "filenSignInConsent"
        property string device: ""
        property string route: ""
        property string authentication: ""
        property bool backup: false
        property string kind: "filen"
        property bool graphical: false
        title: (kind === "tailscale" ? "Connect Tailscale on " : kind === "folder" ? "Private backup folder on " : kind === "public" ? "Publish website on " : backup ? "Enable Filen backup on " : "Connect Filen on ") + device
        modal: true; anchors.centerIn: parent
        width: Math.min(520, workspace.width - 30)
        contentWidth: width - leftPadding - rightPadding
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Item {
            implicitHeight: filenMessage.implicitHeight
            Caption {
                id: filenMessage; width: filenConsent.contentWidth
                text: filenConsent.kind === "tailscale"
                    ? "Connect only this verified test Pi to your Tailscale account using the official login link in your laptop browser. Existing connected accounts/settings are preserved. This does not enable public access. Pi administrator approval and detached USB data are required."
                    : filenConsent.kind === "folder"
                    ? "Contact this Pi's existing Filen account to create/check only the private destination selected at installation. Confirm the displayed account and folder in the session. Existing contents/history are preserved. No uploads or service changes are enabled."
                    : filenConsent.kind === "public"
                    ? "This exposes this Pi's password-protected website to the INTERNET through Tailscale Funnel, and can persist after reboot. It may configure its HTTPS name and restart only the website, retaining original files for recovery. Maintenance is not forwarded. Use synthetic test files only. A separate explicit public-exposure confirmation is required in the session."
                    : filenConsent.backup
                    ? "This starts automatic uploads from this test Pi's USB storage. Continue only with synthetic test files, "
                        + "USB data disconnected and separate Pi power. Check the source and dedicated empty test cloud "
                        + "folder displayed in the tab before approving. Do not use the working Pi's backup folder. "
                        + "An active service does not prove a completed transfer. Verify a downloaded test file afterward."
                    : "Continue only for your prepared test Pi with USB data disconnected and separate power. "
                    + "Sign in to Filen privately in the new tab. Enter the Pi administrator password when asked. "
                    + "This stores a private Filen credential on that Pi. It does not enable backup or upload files. "
                    + "The Pi needs the updated installer. If it reports an error, stop without retrying."
            }
        }
        onAccepted: {
            if (workspace.controller.state.accountBusy) return
            if (graphical && kind === "tailscale") workspace.controller.connectTailscaleGraphically(device, route, authentication)
            else if (graphical && kind === "public") workspace.controller.enablePublicWebsiteGraphically(device, route, authentication)
            else if (kind === "tailscale") workspace.controller.connectTailscale(device, route, authentication)
            else if (kind === "folder") workspace.controller.prepareFilenFolder(device, route, authentication)
            else if (kind === "public") workspace.controller.enablePublicWebsite(device, route, authentication)
            else if (backup) workspace.controller.enableFilenBackup(device, route, authentication)
            else workspace.controller.connectFilen(device, route, authentication)
            workspace.activeSession = Math.max(0, workspace.panes.length - 1)
            workspace.showSessionDetails = false
            workspace.focusTerminal()
        }
    }
    Shortcut { sequence: "F6"; enabled: workspace.visible; onActivated: deviceChoice.forceActiveFocus() }
    Shortcut { sequence: "Ctrl+Shift+C"; enabled: workspace.visible && workspace.current !== null; onActivated: workspace.current.copy() }
    Shortcut { sequence: "Ctrl+Shift+V"; enabled: workspace.visible && workspace.current !== null; onActivated: workspace.current.paste() }
    Ui.Dialog { theme: workspace.style;
        id: pasteConfirmation
        parent: Overlay.overlay
        anchors.centerIn: parent
        width: Math.min(440, workspace.width - 24)
        contentWidth: width - leftPadding - rightPadding
        modal: true; title: "Confirm terminal paste"
        visible: workspace.current ? workspace.current.state.pastePending : false
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Item {
            implicitHeight: pasteMessage.implicitHeight
            Caption {
                id: pasteMessage
                width: pasteConfirmation.contentWidth
                text: "Clipboard text contains line breaks or control characters. Pasting may execute commands. Paste into this frozen session?"
            }
        }
        onAccepted: if (workspace.current) workspace.current.confirmPaste(true)
        onRejected: if (workspace.current) workspace.current.confirmPaste(false)
    }
}
