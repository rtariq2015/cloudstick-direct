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
    function openSetup(name, authentication) {
        setupGuide = true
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
        filenConsent.device = workspace.device
        filenConsent.route = workspace.route
        filenConsent.authentication = workspace.authentication
        filenConsent.kind = kind
        filenConsent.backup = backup
        filenConsent.open()
    }
    function focusTerminal() {
        const item = views.itemAt(activeSession)
        if (item && visible) item.focusTerminal()
    }
    onActiveSessionChanged: focusTerminal()
    onPanesChanged: if (activeSession >= panes.length) activeSession = Math.max(0, panes.length - 1)

    component Caption: Ui.Body { theme: workspace.style }
    component Action: Ui.Button { theme: workspace.style; property bool selected: false; emphasis: selected }
    ColumnLayout {
        anchors.fill: parent; anchors.margins: workspace.compact ? 10 : workspace.width < 750 ? 14 : 24; spacing: workspace.compact ? 5 : 9
        ScrollView {
            id: accountScroll; Layout.fillWidth: true; clip: true
            Layout.preferredHeight: Math.min(accountControls.implicitHeight, workspace.height * (workspace.panes.length ? 0.45 : 0.9))
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ColumnLayout {
                id: accountControls; width: accountScroll.availableWidth; spacing: workspace.compact ? 5 : 9
        Caption { visible: !workspace.compact; text: workspace.setupGuide ? "Finish CloudStick setup" : "Terminal"; font.pixelSize: 25; font.weight: Font.DemiBold }
        Caption {
            Layout.fillWidth: true
            text: workspace.setupGuide ? "Guided account setup · choose each action and confirm before it starts." : workspace.compact ? "Interactive account shell · your commands can change the device." : "Interactive account shell · commands you type can change the device. Separate from the read-only dashboard."
            color: workspace.shell.muted
        }
        Caption { objectName: "accountSetupGuide"; Layout.fillWidth: true; visible: workspace.setupGuide && !workspace.panes.length
            text: "Choose your verified test Pi. Connect Tailscale, then Filen. Confirm the private backup folder before enabling uploads. Each action opens guided prompts on your laptop; no Linux commands are needed. Existing connections should be preserved, not signed in again." }
        Action { objectName: "accountSetupDevices"; visible: workspace.setupGuide && !workspace.panes.length; text: "Find / verify my Pi in Devices"; onClicked: workspace.shell.selectedPage = "Devices" }
        Action { visible: workspace.setupGuide; text: "Review setup results"; onClicked: workspace.shell.selectedPage = "Diagnostics" }
        Caption { objectName: "accountPasswordHelp"; Layout.fillWidth: true; visible: workspace.setupGuide
            text: workspace.panes.length ? "Enter passwords in the session below. SSH / sudo = Pi password; Filen = cloud account. Type lowercase yes when asked." : "SSH password and [sudo] password: your Pi login password. Email/password/MFA: your Filen account. Password typing may show no characters. Sign-in does not enable uploads. At a yes prompt, type lowercase yes. If a session fails, stop and read the result; do not keep retrying." }
        Caption { objectName: "accountUsbHelp"; Layout.fillWidth: true; visible: workspace.setupGuide && !workspace.panes.length
            text: "Before account setup, safely eject the virtual USB drive on your laptop, disconnect only the Pi USB DATA cable, and keep the Pi powered separately with Wi-Fi connected. If the safety check still blocks setup, stop for diagnosis. Do not bypass it." }
        RowLayout {
            Layout.fillWidth: true; spacing: 7
            Ui.Select { theme: workspace.style;
                id: deviceChoice; objectName: "terminalDevice"; Layout.fillWidth: true; Layout.minimumWidth: 100
                model: workspace.names; Accessible.name: "Terminal device"
            }
            Ui.Select { theme: workspace.style;
                model: ["local", "tailscale"]; Accessible.name: "Explicit terminal route"
                Layout.preferredWidth: 110
                onActivated: workspace.route = currentText
            }
            Ui.Select { theme: workspace.style;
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
            objectName: "terminalTailscaleSignIn"; text: "Connect Tailscale"
            enabled: workspace.device !== "" && workspace.controller.state.available
            onClicked: workspace.requestAccount("tailscale", false)
        }
        Action {
            objectName: "terminalFilenSignIn"; text: "Connect Filen"
            enabled: workspace.device !== "" && workspace.controller.state.available
            onClicked: {
                filenConsent.device = workspace.device
                filenConsent.route = workspace.route
                filenConsent.authentication = workspace.authentication
                filenConsent.kind = "filen"
                filenConsent.backup = false
                filenConsent.open()
            }
        }
        Action {
            objectName: "terminalFilenBackup"; text: "Enable Filen backup"
            enabled: workspace.device !== "" && workspace.controller.state.available
            onClicked: {
                filenConsent.device = workspace.device
                filenConsent.route = workspace.route
                filenConsent.authentication = workspace.authentication
                filenConsent.kind = "filen"
                filenConsent.backup = true
                filenConsent.open()
            }
        }
        Action {
            objectName: "terminalFilenFolder"; text: "Create / check private backup folder"
            enabled: workspace.device !== "" && workspace.controller.state.available
            onClicked: workspace.requestAccount("folder", false)
        }
        Action {
            objectName: "terminalPublicWebsite"; text: "Optional · publish password-protected website"
            enabled: workspace.device !== "" && workspace.controller.state.available
            onClicked: workspace.requestAccount("public", false)
        }
        Caption { objectName: "accountRemoteAccessHelp"; Layout.fillWidth: true; visible: workspace.setupGuide && !workspace.panes.length
            text: "Use the laptop browser for the Tailscale sign-in link. Public website access is optional and separately approved; the maintenance port is never published. For Filen, choose the destination during SD preparation, confirm the private folder here, then enable backup. Existing account credentials and synchronization history are preserved. Updated compatible Pi helpers are required; an unsupported-helper error must not be bypassed." }
        Action { objectName: "accountSetupOverview"; visible: workspace.setupGuide && !workspace.panes.length
            text: "Open Overview · select the same Pi to check it"; onClicked: workspace.shell.selectedPage = "Overview" }
        Action { objectName: "accountAdvancedTerminal"; visible: workspace.setupGuide && !workspace.panes.length
            text: "Advanced · show regular terminal"; onClicked: workspace.setupGuide = false }
        Caption { Layout.fillWidth: true; visible: !workspace.panes.length || !workspace.controller.state.message.startsWith("Interactive account shell."); text: workspace.controller.state.message; color: workspace.shell.muted }
            }
        }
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
            Layout.fillWidth: true; visible: workspace.current !== null
            text: workspace.current ? workspace.current.state.name + " · " + workspace.current.state.identity + " · " + workspace.current.state.route + " · " + workspace.current.state.authentication : ""
            font.weight: Font.DemiBold
            Accessible.description: workspace.current ? "Pinned host fingerprint " + workspace.current.state.fingerprint : ""
            ToolTip.visible: identityHover.hovered
            ToolTip.text: workspace.current ? "Pinned host fingerprint: " + workspace.current.state.fingerprint : ""
            HoverHandler { id: identityHover }
        }
        Caption {
            Layout.fillWidth: true; visible: workspace.current !== null
            text: workspace.current ? workspace.current.state.status.toUpperCase() + " · authentication " + workspace.current.state.evidence + " · " + workspace.current.state.detail : ""
            color: workspace.current && workspace.current.state.status === "error" ? (workspace.shell.dark ? "#ff9b9b" : "#a32635") : workspace.shell.muted
        }
        Flow {
            Layout.fillWidth: true; spacing: 6; visible: workspace.current !== null
            Action { text: "Disconnect"; enabled: workspace.current && !workspace.current.state.revoked; onClicked: workspace.current.disconnectSession() }
            Action { text: "Reconnect"; enabled: workspace.current && workspace.current.state.revoked && workspace.current.state.canReconnect; onClicked: workspace.controller.reconnect(workspace.activeSession) }
            Action { text: "Close tab"; onClicked: workspace.controller.closeTab(workspace.activeSession) }
            Action { text: "Copy"; enabled: workspace.current && !workspace.current.state.revoked; onClicked: { workspace.current.copy(); workspace.focusTerminal() } }
            Action { text: "Paste"; enabled: workspace.current && !workspace.current.state.revoked; onClicked: { workspace.current.paste(); workspace.focusTerminal() } }
            Action { text: "Clear scrollback"; enabled: workspace.current && !workspace.current.state.revoked; onClicked: { workspace.current.clearScrollback(); workspace.focusTerminal() } }
        }
        Rectangle {
            Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 100
            color: workspace.shell.surface; border.color: workspace.shell.line; radius: 8
            Caption {
                anchors.centerIn: parent; width: parent.width - 48
                horizontalAlignment: Text.AlignHCenter; visible: workspace.panes.length === 0
                text: workspace.setupGuide ? "Choose your Pi and sign-in method above, then Connect Filen.\nNo connection or upload starts automatically." : "Your shell workspace is ready\nChoose a device, route and sign-in method, then Connect.\nNo connection starts automatically."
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
        Flow {
            Layout.fillWidth: true; spacing: 5; visible: workspace.current !== null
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
            if (kind === "tailscale") workspace.controller.connectTailscale(device, route, authentication)
            else if (kind === "folder") workspace.controller.prepareFilenFolder(device, route, authentication)
            else if (kind === "public") workspace.controller.enablePublicWebsite(device, route, authentication)
            else if (backup) workspace.controller.enableFilenBackup(device, route, authentication)
            else workspace.controller.connectFilen(device, route, authentication)
            workspace.activeSession = Math.max(0, workspace.panes.length - 1)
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
