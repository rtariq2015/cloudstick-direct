import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import QtQuick.Dialogs as Dialogs
import "ui" as Ui

Rectangle {
    id: root
    objectName: "filesWorkspace"
    required property var shell
    required property var controller
    required property var names
    Ui.Theme { id: fallbackTheme; dark: root.shell.dark }
    readonly property var style: root.shell.designTheme || fallbackTheme
    color: shell.bg
    property bool advancedTools: false
    Dialogs.FolderDialog {
        id: downloads
        title: "Save downloaded files in"
        onAccepted: root.controller.chooseDownloads(selectedFolder)
    }
    property var selectionBridge: null
    readonly property var saved: selectionBridge ? selectionBridge.state : null
    property string route: saved && saved.mode === "tailscale" ? "tailscale" : "local"
    property string authentication: saved ? saved.authentication : controller.state.authChoices[0]
    function syncSelection() {
        if (!saved || viewState.locked) return
        device.currentIndex = names.indexOf(saved.selected)
        route = saved.mode === "tailscale" || (saved.mode === "automatic" && saved.privateOnly) ? "tailscale" : "local"
        authentication = saved.authentication
    }
    onSavedChanged: Qt.callLater(syncSelection)
    onVisibleChanged: if (visible) Qt.callLater(syncSelection)
    readonly property bool deviceLocked: viewState.locked
    onDeviceLockedChanged: if (!deviceLocked) Qt.callLater(syncSelection)
    property string conflict: "ask"
    property string mutation: "mkdir"
    property string narrowPane: "local"
    readonly property bool narrow: width < 780
    readonly property var viewState: controller.state
    function verificationText(value) {
        switch (value) {
        case "sha256-readback": return "Remote copy verified by SHA-256 readback"
        case "sha256-local-reread": return "Local copy verified by SHA-256 reread"
        case "unverified": return "Unverified"
        case "pending": return "Verification pending"
        case "not-applicable": return "Verification not applicable"
        default: return "Unverified"
        }
    }
    component Copy: Ui.Body { theme: root.style }
    function reveal(item) {
        var ancestor = item.parent
        while (ancestor && ancestor !== body) ancestor = ancestor.parent
        if (!ancestor) return
        var point = item.mapToItem(body, 0, 0)
        var target = body.contentY
        if (point.y < 8) target += point.y - 8
        else if (point.y + item.height > body.height - 8) target += point.y + item.height - body.height + 8
        body.contentY = Math.max(0, Math.min(target, body.contentHeight - body.height))
    }
    component Action: Ui.Button { theme: root.style; onActiveFocusChanged: if (activeFocus) root.reveal(this) }
    component Pane: Rectangle {
        id: pane
        objectName: side + "Pane"
        required property string side
        readonly property var paneState: root.viewState[side]
        color: root.shell.surface; radius: root.style.cardRadius
        implicitHeight: 410
        ColumnLayout {
            anchors.fill: parent; anchors.margins: 14; spacing: 6
            RowLayout {
                Layout.fillWidth: true
                Ui.IconBadge { theme: root.style; kind: pane.side === "local" ? "Files" : "Devices"; size: 32 }
                Copy { text: pane.side === "local" ? "On this computer" : (root.viewState.device || "CloudStick files"); font.weight: Font.DemiBold; Layout.fillWidth: true }
                Copy { visible: pane.side === "remote" && !root.viewState.writable; text: "Read-only"; color: root.style.muted; font.pixelSize: root.style.secondarySize }
                Copy { visible: pane.paneState.selection.length > 0; text: pane.paneState.selection.length + " selected"; color: root.shell.muted }
            }
            RowLayout {
                Layout.fillWidth: true
                Copy { visible: !root.advancedTools; Layout.fillWidth: true; text: root.viewState.atRoot ? "USB drive" : pane.paneState.path.split("/").pop(); elide: Text.ElideRight; wrapMode: Text.NoWrap }
                Action { text: "‹"; Accessible.name: pane.side + " Back"; enabled: pane.paneState.canBack && !pane.paneState.loading; onClicked: root.controller.history(pane.side, -1) }
                Action { text: "›"; Accessible.name: pane.side + " Forward"; enabled: pane.paneState.canForward && !pane.paneState.loading; onClicked: root.controller.history(pane.side, 1) }
                Action { visible: root.advancedTools || !root.viewState.atRoot; text: "↑"; Accessible.name: pane.side + " Parent"; enabled: !pane.paneState.loading; onClicked: root.controller.parentDirectory(pane.side) }
                Action { objectName: pane.side + "Refresh"; text: "↻"; Accessible.name: pane.side + " Refresh folder"; enabled: !pane.paneState.loading && (pane.side === "local" || (root.viewState.ready && !!pane.paneState.path)); onClicked: root.controller.navigate(pane.side, pane.paneState.path) }
                Ui.Input { theme: root.style; onActiveFocusChanged: if (activeFocus) root.reveal(this); placeholderTextColor: root.shell.muted; id: address; visible: root.advancedTools; objectName: pane.side + "Address"; Layout.fillWidth: true; implicitHeight: 42; text: pane.paneState.path; selectByMouse: true; Accessible.name: pane.side + " directory address"; onAccepted: root.controller.navigate(pane.side, text) }
                Action { visible: root.advancedTools; objectName: pane.side + "Go"; text: "Go"; enabled: !pane.paneState.loading && (pane.side === "local" || (root.viewState.ready && !!pane.paneState.path)); onClicked: root.controller.navigate(pane.side, address.text) }
            }
            Ui.Input { theme: root.style; onActiveFocusChanged: if (activeFocus) root.reveal(this); placeholderTextColor: root.shell.muted; objectName: pane.side + "Filter"; Layout.fillWidth: true; implicitHeight: 42; placeholderText: "Search filenames"; Accessible.name: pane.side + " filename filter"; onTextEdited: root.controller.setFilter(pane.side, text) }
            RowLayout {
                Layout.fillWidth: true
                Ui.Select { theme: root.style;
                    objectName: pane.side + "Sort"; Layout.fillWidth: true; implicitHeight: 42
                    model: ["Name", "Size", "Date", "Type", "Permissions"]
                    Accessible.name: pane.side + " sort column (choose again to reverse)"
                    onActivated: root.controller.sort(pane.side, ["name", "size", "mtime", "type", "permissions"][currentIndex])
                }
                Action { text: pane.paneState.descending ? "↓" : "↑"; Accessible.name: pane.side + " reverse sort"; onClicked: root.controller.sort(pane.side, pane.paneState.sort) }
                Action { text: "Clear"; Accessible.name: pane.side + " clear selection"; enabled: pane.paneState.selection.length > 0; onClicked: root.controller.clearSelection(pane.side) }
            }
            ListView {
                id: list
                objectName: pane.side + "Entries"
                Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 125
                clip: true; model: pane.paneState.entries; spacing: 3
                ScrollBar.vertical: ScrollBar { }
                delegate: Rectangle {
                    id: row
                    required property var modelData
                    required property int index
                    width: list.width - 10; height: 62
                    color: modelData.selected ? root.shell.tint : pointer.hovered ? root.shell.subtle : "transparent"
                    radius: root.style.radius
                    HoverHandler { id: pointer }
                    RowLayout {
                        anchors.fill: parent; anchors.margins: 4; spacing: 5
                        CheckBox {
                            objectName: pane.side + "Check" + row.index
                            checked: row.modelData.selected; enabled: row.modelData.selectable
                            Accessible.name: "Select " + row.modelData.name
                            Accessible.description: row.modelData.type + " · " + row.modelData.permissionsText
                            onClicked: root.controller.select(pane.side, row.modelData.path, true, false)
                        }
                        Ui.Icon { kind: row.modelData.type === "directory" ? "Files" : "Document"; dark: root.style.dark }
                        Item {
                            Layout.fillWidth: true; Layout.fillHeight: true
                            ColumnLayout {
                                anchors.left: parent.left; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter
                                spacing: 3
                                Copy { Layout.fillWidth: true; text: row.modelData.name; elide: Text.ElideRight; wrapMode: Text.NoWrap; font.weight: Font.DemiBold }
                                Copy { Layout.fillWidth: true; text: row.modelData.sizeText + " · " + row.modelData.dateText; color: root.shell.muted; font.pixelSize: root.style.secondarySize; elide: Text.ElideRight; wrapMode: Text.NoWrap }
                            }
                            MouseArea {
                                objectName: pane.side + "Entry" + row.index
                                anchors.fill: parent
                                onClicked: mouse => { list.currentIndex = row.index; list.forceActiveFocus(); root.controller.select(pane.side, row.modelData.path, !!(mouse.modifiers & Qt.ControlModifier), !!(mouse.modifiers & Qt.ShiftModifier)) }
                                onDoubleClicked: if (row.modelData.type === "directory") root.controller.navigate(pane.side, row.modelData.path)
                            }
                        }
                        Action { text: "Open"; visible: row.modelData.type === "directory"; onClicked: root.controller.navigate(pane.side, row.modelData.path) }
                    }
                }
                Keys.onSpacePressed: event => { if (currentIndex >= 0 && currentIndex < count) root.controller.select(pane.side, pane.paneState.entries[currentIndex].path, true, !!(event.modifiers & Qt.ShiftModifier)); event.accepted = true }
                Keys.onReturnPressed: if (currentIndex >= 0 && currentIndex < count && pane.paneState.entries[currentIndex].type === "directory") root.controller.navigate(pane.side, pane.paneState.entries[currentIndex].path)
                Copy { anchors.centerIn: parent; width: parent.width - 20; horizontalAlignment: Text.AlignHCenter; visible: !list.count; color: root.shell.muted; text: pane.paneState.loading ? "Loading…" : pane.side === "remote" && !root.viewState.ready ? "Explicitly connect to browse remote files." : "No entries. Refresh or choose a directory." }
            }
        }
    }
    Flickable {
        id: body
        objectName: "filesScroll"
        anchors.fill: parent; anchors.margins: 24
        contentWidth: width; contentHeight: content.implicitHeight
        clip: true; boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { }
        ColumnLayout {
            id: content
            width: Math.min(body.width - 10, 1140); x: Math.round((body.width - width) / 2); spacing: 12
            Ui.PageHeader { theme: root.style; title: "Files"; subtitle: root.advancedTools ? "Advanced file tools" : (root.viewState.locked ? root.viewState.device : root.saved?.selected || "Select a CloudStick in Devices") }
            Flow {
                Layout.fillWidth: true; spacing: 8
                Action {
                    objectName: "openUsb"; visible: !root.advancedTools && !root.viewState.locked
                    text: "Open USB files"; emphasis: true; enabled: !!root.saved?.selected
                    onClicked: { root.syncSelection(); root.controller.openUsb(root.saved.selected, root.route, root.authentication) }
                }
                Action { visible: !root.advancedTools && root.viewState.locked; text: "Close USB files"; onClicked: root.controller.disconnectSession() }
                Action { objectName: "fileMode"; visible: !root.viewState.locked; text: root.advancedTools ? "Back to USB files" : "Advanced file tools"; onClicked: root.advancedTools = !root.advancedTools }
            }
            Copy { Layout.fillWidth: true; visible: !root.advancedTools && !root.viewState.locked && !root.viewState.usb; text: "Wait for the USB host to finish writing before you save copies." }
            Flow {
                visible: root.advancedTools
                Layout.fillWidth: true
                spacing: 8
                Ui.Select { theme: root.style; id: device; objectName: "filesDevice"; width: 170; implicitHeight: 42; model: root.viewState.locked ? [root.viewState.device] : root.names; enabled: !root.viewState.locked; Accessible.name: "Files device"; onActivated: if (root.selectionBridge) root.selectionBridge.selectDevice(currentText); onCurrentTextChanged: { if (!root.viewState.locked && startFolder.folderDevice !== currentText) { startFolder.clear(); startFolder.folderDevice = currentText } } }
                Ui.Input { theme: root.style; onActiveFocusChanged: if (activeFocus) root.reveal(this);
                    id: startFolder
                    objectName: "filesStartFolder"
                    property string folderDevice: ""
                    width: Math.min(320, content.width - 12); implicitHeight: 42
                    visible: !root.viewState.locked
                    enabled: !root.viewState.locked
                    selectByMouse: true
                    placeholderText: "Folder on your CloudStick"
                    placeholderTextColor: root.shell.muted
                    color: root.shell.ink
                    Accessible.name: "Start folder"
                    Accessible.description: "Enter the full remote folder path. Only this folder will be listed when you connect."
                    background: Rectangle { radius: 7; color: root.shell.surface; border.color: startFolder.activeFocus ? root.shell.accent : root.shell.line }
                }
                Action { objectName: "filesConnect"; text: "Connect"; emphasis: true; visible: !root.viewState.locked; enabled: !root.viewState.locked && device.currentText !== "" && root.controller.validStartFolder(startFolder.text); onClicked: root.controller.connectDevice(device.currentText, root.route, root.authentication, startFolder.text) }
                Action { objectName: "filesDisconnect"; text: "Disconnect"; visible: root.viewState.locked; enabled: root.viewState.locked; onClicked: root.controller.disconnectSession() }
            }
            Copy { objectName: "filesStatus"; visible: root.advancedTools || root.viewState.usb || root.viewState.connection === "error"; Layout.fillWidth: true; text: root.viewState.message; color: root.shell.accent }
            Copy { Layout.fillWidth: true; visible: root.advancedTools && root.viewState.locked; text: root.viewState.device + " · " + root.viewState.connection }
            Flow {
                Layout.fillWidth: true; spacing: 6; visible: root.advancedTools && root.viewState.ready
                Action { objectName: "filesAuthorize"; text: "Authorize private workspace…"; enabled: root.viewState.ready && !root.viewState.writable; onClicked: root.controller.propose("authorize", "", "ask") }
                Action { text: "Open workspace"; enabled: root.viewState.ready && root.viewState.writable; onClicked: root.controller.navigate("remote", root.viewState.workspace) }
                Copy { width: Math.min(400, content.width); text: root.viewState.writable ? "Write grant: " + root.viewState.workspace : "READ-ONLY · Fixed destination: " + (root.viewState.home ? root.viewState.home + "/CloudStick-Transfers" : "<server home>/CloudStick-Transfers") }
            }
            Flow {
                Layout.fillWidth: true; spacing: 6
                visible: root.advancedTools
                Action { objectName: "filesUpload"; text: "Upload selected →"; enabled: root.viewState.ready && root.viewState.canWriteHere && root.viewState.local.selection.length > 0; onClicked: root.controller.propose("upload", "", root.conflict) }
                Action { objectName: "filesDownload"; text: "← Download selected"; enabled: root.viewState.ready && root.viewState.remote.selection.length > 0; onClicked: root.controller.propose("download", "", root.conflict) }
                Action { objectName: "filesMkdir"; text: "New folder…"; visible: root.viewState.canWriteHere; enabled: root.viewState.ready && root.viewState.canWriteHere; onClicked: { root.mutation = "mkdir"; newName.text = ""; naming.open() } }
            }
            Flow {
                visible: !root.advancedTools
                Layout.fillWidth: true; spacing: 8
                Action { text: "Choose download folder…"; onClicked: { downloads.currentFolder = root.viewState.downloadFolder; downloads.open() } }
                Action { objectName: "saveUsb"; text: "Save to this computer"; emphasis: true; visible: root.viewState.ready; enabled: root.viewState.remote.selection.length > 0 && !root.viewState.remote.loading; onClicked: root.controller.propose("download", "", "ask") }
                Action { text: "Open downloaded folder"; visible: root.viewState.downloaded; onClicked: root.controller.openDownloaded() }
            }
            Copy { visible: !root.advancedTools; Layout.fillWidth: true; text: "Download folder · " + root.viewState.folderLabel }
            Ui.Details {
                theme: root.style
                Layout.fillWidth: true
                objectName: "filesQueueTitle"
                visible: root.viewState.jobs.length > 0
                title: "Transfers · " + root.viewState.jobs.length
                expanded: !root.advancedTools || root.viewState.jobs.some(job => ["queued", "transferring", "verifying", "committing"].includes(job.state))
                ScrollView {
                    id: transferScroll
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.min(200, transferRows.implicitHeight)
                    clip: true
                    ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                    ColumnLayout {
                        id: transferRows
                        width: transferScroll.availableWidth
                        spacing: 6
                        Repeater {
                            model: root.viewState.jobs
                            delegate: Rectangle {
                                required property var modelData
                                objectName: "filesJob" + modelData.job_id
                                Layout.fillWidth: true; implicitHeight: jobContent.implicitHeight + 16
                                color: root.shell.surface; border.color: root.shell.line; radius: 7
                                ColumnLayout {
                                    id: jobContent
                                    anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 8
                                    RowLayout {
                                        Layout.fillWidth: true
                                        Copy { Layout.fillWidth: true; text: modelData.operation + " · " + modelData.name + " · " + modelData.state; font.bold: true }
                                        Action { objectName: "filesCancel" + modelData.job_id; text: "Cancel"; enabled: ["queued", "transferring", "verifying", "committing"].indexOf(modelData.state) >= 0; onClicked: root.controller.cancel(modelData.job_id) }
                                    }
                                    ProgressBar { Layout.fillWidth: true; from: 0; to: modelData.total > 0 ? modelData.total : 1; value: modelData.bytes; indeterminate: modelData.total == null && modelData.state === "transferring" }
                                    Copy { Layout.fillWidth: true; text: modelData.bytes + " / " + (modelData.total == null ? "unknown" : modelData.total) + " B · " + (modelData.speed_bps == null ? "unknown speed" : Math.round(modelData.speed_bps) + " B/s") + " · " + root.verificationText(modelData.verification) + "\n" + modelData.detail }
                                }
                            }
                        }
                    }
                }
            }
            RowLayout {
                visible: root.advancedTools && root.narrow
                spacing: 8
                Action { text: "Laptop"; emphasis: root.narrowPane === "local"; onClicked: root.narrowPane = "local" }
                Action { text: "CloudStick"; emphasis: root.narrowPane === "remote"; onClicked: root.narrowPane = "remote" }
            }
            GridLayout {
                Layout.fillWidth: true; columns: root.narrow || !root.advancedTools ? 1 : 2; columnSpacing: 12; rowSpacing: 12
                Pane { side: "local"; visible: root.advancedTools && (!root.narrow || root.narrowPane === side); Layout.fillWidth: true; Layout.preferredHeight: Math.max(340, root.height - 398) }
                Pane { side: "remote"; visible: root.advancedTools ? !root.narrow || root.narrowPane === side : root.viewState.ready && !!root.viewState.remote.path; Layout.fillWidth: true; Layout.preferredHeight: Math.max(340, root.height - 398) }
            }
            Ui.Details {
                theme: root.style
                visible: root.advancedTools; objectName: "filesConnectionDetails"
                title: "Advanced connection settings"
                Layout.fillWidth: true
                Flow {
                    Layout.fillWidth: true
                    spacing: 8
                    Ui.Select { theme: root.style; objectName: "filesRoute"; width: 115; implicitHeight: 42; model: ["local", "tailscale"]; enabled: !root.viewState.locked; Accessible.name: "Explicit Files route"; currentIndex: model.indexOf(root.route); onActivated: { root.route = currentText; if (root.selectionBridge) root.selectionBridge.setRoute(currentText) } }
                    Ui.Select { theme: root.style; objectName: "filesAuthentication"; width: 235; implicitHeight: 42; model: root.viewState.authChoices; enabled: !root.viewState.locked; Accessible.name: "Files sign-in method"; currentIndex: model.indexOf(root.authentication); onActivated: { root.authentication = currentText; if (root.selectionBridge) root.selectionBridge.setAuthentication(currentText) } }

                }
            }
            Ui.Details {
                theme: root.style
                visible: root.advancedTools; objectName: "filesTransferDetails"
                title: "File and transfer options"
                Layout.fillWidth: true
                Flow {
                    Layout.fillWidth: true; spacing: 6
                    Ui.Select { theme: root.style; implicitHeight: 42; objectName: "filesConflictPolicy"; model: ["Ask on conflict", "Keep Both", "Skip", "Replace (confirm)"]; Accessible.name: "Transfer conflict policy"; onActivated: root.conflict = ["ask", "keep-both", "skip", "replace"][currentIndex] }
                    Action { objectName: "filesRename"; text: "Rename…"; enabled: root.viewState.ready && root.viewState.canWriteHere && root.viewState.remote.selection.length === 1; onClicked: { root.mutation = "rename"; newName.text = ""; naming.open() } }
                    Action { objectName: "filesDelete"; text: "Delete one entry…"; enabled: root.viewState.ready && root.viewState.canWriteHere && root.viewState.remote.selection.length === 1; onClicked: root.controller.propose("delete", "", "ask") }
                }
            }
            Item { implicitHeight: 12 }
        }
    }
    Ui.Dialog { theme: root.style;
        id: naming; objectName: "filesNameDialog"
        parent: Overlay.overlay; modal: true; title: root.mutation === "mkdir" ? "New remote folder" : "Rename remote selection"
        width: Math.min(500, root.shell.width - 40); height: Math.min(280, root.shell.height - 40)
        x: (parent.width - width) / 2; y: (parent.height - height) / 2
        contentItem: Ui.Input { theme: root.style; onActiveFocusChanged: if (activeFocus) root.reveal(this); placeholderTextColor: root.shell.muted; id: newName; selectByMouse: true; Accessible.name: "New remote name"; placeholderText: "Single filename or folder name" }
        footer: DialogButtonBox {
            Action { text: "Cancel"; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole; onClicked: naming.close() }
            Action { text: "Review exact plan"; DialogButtonBox.buttonRole: DialogButtonBox.AcceptRole; enabled: newName.text.length > 0; onClicked: { naming.close(); root.controller.propose(root.mutation, newName.text, "ask") } }
        }
    }
    Ui.Dialog { theme: root.style;
        id: confirmation; objectName: "filesConfirmation"
        parent: Overlay.overlay; modal: true; closePolicy: Popup.CloseOnEscape
        title: "Confirm exact " + (root.viewState.plan.operation || "operation")
        visible: !!root.viewState.plan.plan_id
        width: Math.min(620, root.shell.width - 40); height: Math.min(510, root.shell.height - 40)
        x: (parent.width - width) / 2; y: (parent.height - height) / 2
        onClosed: replacement.checked = false
        onRejected: {
            root.controller.dismissPlan()
            Qt.callLater(function() {
                if (root.viewState.plan.plan_id) confirmation.open()
            })
        }
        contentItem: Flickable {
            id: confirmScroll; clip: true; contentWidth: width; contentHeight: confirmBody.implicitHeight
            ScrollBar.vertical: ScrollBar { }
            ColumnLayout {
                id: confirmBody; width: confirmScroll.width - 12; spacing: 12
                Copy { Layout.fillWidth: true; text: root.viewState.plan.summary || "" }
                Copy { Layout.fillWidth: true; text: "Destination: " + (root.viewState.plan.destination || "") + "\nCount: " + (root.viewState.plan.item_count == null ? "unknown" : root.viewState.plan.item_count) + " · Bytes: " + (root.viewState.plan.total_bytes == null ? "unknown" : root.viewState.plan.total_bytes) }
                Copy { Layout.fillWidth: true; visible: (root.viewState.plan.sources || []).length > 0; text: "Selected files and folders\n" + (root.viewState.plan.sources || []).map(path => root.advancedTools ? path : path.split("/").pop()).join("\n") }
                Flow {
                    Layout.fillWidth: true; spacing: 6; visible: (root.viewState.plan.conflicts || []).length > 0
                    Action { text: "Keep Both"; onClicked: { replacement.checked = false; root.controller.chooseConflict("keep-both") } }
                    Action { text: "Skip"; onClicked: { replacement.checked = false; root.controller.chooseConflict("skip") } }
                    Action { text: "Review replacement"; onClicked: { replacement.checked = false; root.controller.chooseConflict("replace") } }
                }
                Copy { Layout.fillWidth: true; visible: root.viewState.plan.operation === "authorize"; text: "Grant writes only to this exact private CloudStick-Transfers workspace. This is separate from connecting. Protected storage stays read-only." }
                Copy { Layout.fillWidth: true; visible: (root.viewState.plan.conflicts || []).length > 0; text: "Conflicting targets:\n" + (root.viewState.plan.conflicts || []).join("\n") }
                Copy { Layout.fillWidth: true; visible: !!root.viewState.plan.requires_overwrite; text: "The listed existing targets will be replaced after verification. Another program may still change them. Choose Keep Both to avoid replacing them, or Skip to leave them unchanged."; color: root.shell.accent }
                CheckBox {
                    id: replacement; objectName: "filesOverwriteConsent"; Layout.fillWidth: true
                    visible: !!root.viewState.plan.requires_overwrite
                    contentItem: Copy { text: "I explicitly approve replacing the exact listed targets"; leftPadding: 40 }
                    Accessible.name: "Explicitly approve listed replacements"
                    onActiveFocusChanged: if (activeFocus) confirmScroll.contentY = Math.max(0, confirmScroll.contentHeight - confirmScroll.height)
                }
            }
        }
        footer: DialogButtonBox {
            Action { objectName: "filesReject"; text: "Cancel"; DialogButtonBox.buttonRole: DialogButtonBox.ActionRole; onClicked: root.controller.dismissPlan() }
            Action { objectName: "filesConfirm"; text: root.viewState.plan.operation === "authorize" ? "Grant exact workspace" : "Confirm operation"; DialogButtonBox.buttonRole: DialogButtonBox.ActionRole; enabled: !(root.viewState.plan.conflict === "ask" && (root.viewState.plan.conflicts || []).length > 0) && (!root.viewState.plan.requires_overwrite || replacement.checked); onClicked: root.controller.confirm(replacement.checked) }
        }
    }
}
