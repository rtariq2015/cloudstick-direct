import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtWebEngine
import QtWebChannel

Rectangle {
    id: workspace
    objectName: "terminalWorkspace"
    required property var shell
    required property var controller
    required property var names
    readonly property bool compact: height < 650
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
    function focusTerminal() {
        const item = views.itemAt(activeSession)
        if (item && visible) item.focusTerminal()
    }
    onActiveSessionChanged: focusTerminal()
    onPanesChanged: if (activeSession >= panes.length) activeSession = Math.max(0, panes.length - 1)

    component Caption: Label {
        textFormat: Text.PlainText
        color: workspace.shell.ink
        wrapMode: Text.WordWrap
        font.family: "DejaVu Sans"
        font.pixelSize: 12
    }
    component Action: Button {
        property bool selected: false
        implicitHeight: 36
        font.pixelSize: 12
        Accessible.name: text
        background: Rectangle {
            radius: 7; color: parent.down || parent.selected ? workspace.shell.tint : workspace.shell.surface
            border.color: parent.activeFocus || parent.selected ? workspace.shell.accent : workspace.shell.line
        }
    }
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
            text: "1 · Choose and verify your TEST Pi below. If it is missing, register it in Devices and verify its SSH fingerprint first.\n2 · Connect Filen, complete sign-in, then Enable Filen backup. These buttons open the existing guided prompts; no Linux command typing is needed.\n3 · Verify a synthetic file reaches the intended cloud folder, download it and compare it. Service status alone is not a backup test." }
        Action { objectName: "accountSetupDevices"; visible: workspace.setupGuide && !workspace.panes.length; text: "Find / verify my Pi in Devices"; onClicked: workspace.shell.selectedPage = "Devices" }
        Caption { objectName: "accountPasswordHelp"; Layout.fillWidth: true; visible: workspace.setupGuide
            text: workspace.panes.length ? "Enter passwords in the session below. SSH / sudo = Pi password; Filen = cloud account. Type lowercase yes when asked." : "SSH password and [sudo] password: your Pi login password. Email/password/MFA: your Filen account. Password typing may show no characters. Sign-in does not enable uploads. At a yes prompt, type lowercase yes. If a session fails, stop and read the result; do not keep retrying." }
        Caption { objectName: "accountUsbHelp"; Layout.fillWidth: true; visible: workspace.setupGuide && !workspace.panes.length
            text: "Before account setup, safely eject the virtual USB drive on your laptop, disconnect only the Pi USB DATA cable, and keep the Pi powered separately with Wi-Fi connected. If the safety check still blocks setup, stop for diagnosis. Do not bypass it." }
        RowLayout {
            Layout.fillWidth: true; spacing: 7
            ComboBox {
                id: deviceChoice; objectName: "terminalDevice"; Layout.fillWidth: true; Layout.minimumWidth: 100
                model: workspace.names; Accessible.name: "Terminal device"
            }
            ComboBox {
                model: ["local", "tailscale"]; Accessible.name: "Explicit terminal route"
                Layout.preferredWidth: 110
                onActivated: workspace.route = currentText
            }
            ComboBox {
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
            objectName: "terminalFilenSignIn"; text: "Connect Filen"
            enabled: workspace.device !== "" && workspace.controller.state.available
            onClicked: {
                filenConsent.device = workspace.device
                filenConsent.route = workspace.route
                filenConsent.authentication = workspace.authentication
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
                filenConsent.backup = true
                filenConsent.open()
            }
        }
        Caption { objectName: "accountRemoteAccessHelp"; Layout.fillWidth: true; visible: workspace.setupGuide && !workspace.panes.length
            text: "Tailscale: use your laptop browser for the Pi's authorization link; the Pi does not need a browser. Private Tailscale access and a public website (Funnel) are separate. This version has guided Filen buttons; graphical Tailscale/Funnel setup and automatic cloud-folder creation are not implemented here." }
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
    Dialog {
        id: filenConsent; objectName: "filenSignInConsent"
        property string device: ""
        property string route: ""
        property string authentication: ""
        property bool backup: false
        title: (backup ? "Enable Filen backup on " : "Connect Filen on ") + device
        modal: true; anchors.centerIn: parent
        width: Math.min(520, workspace.width - 30)
        contentWidth: width - leftPadding - rightPadding
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Item {
            implicitHeight: filenMessage.implicitHeight
            Caption {
                id: filenMessage; width: filenConsent.contentWidth
                text: filenConsent.backup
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
            if (backup) workspace.controller.enableFilenBackup(device, route, authentication)
            else workspace.controller.connectFilen(device, route, authentication)
            workspace.activeSession = Math.max(0, workspace.panes.length - 1)
            workspace.focusTerminal()
        }
    }
    Shortcut { sequence: "F6"; enabled: workspace.visible; onActivated: deviceChoice.forceActiveFocus() }
    Shortcut { sequence: "Ctrl+Shift+C"; enabled: workspace.visible && workspace.current !== null; onActivated: workspace.current.copy() }
    Shortcut { sequence: "Ctrl+Shift+V"; enabled: workspace.visible && workspace.current !== null; onActivated: workspace.current.paste() }
    Dialog {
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
