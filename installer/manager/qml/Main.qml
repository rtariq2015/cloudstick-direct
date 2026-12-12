import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "ui" as Ui

ApplicationWindow {
    id: win
    objectName: "managerWindow"
    readonly property bool updateBlocked: updates.operationsBlocked
    onUpdateBlockedChanged: if (updateBlocked) Qt.callLater(function() { if (win.updateBlocked) win.selectedPage = "Updates" })
    function openAccountSetup(action) {
        if (updateBlocked) { selectedPage = "Updates"; return }
        selectedPage = "Account setup"
        if (!terminalAvailable || !accountTerminal.item) return
        accountTerminal.item.openSetup(manager.state.selected || "", manager.state.authentication)
        if (action && accountTerminal.item.device)
            accountTerminal.item.requestAccount(action, false)
    }
    function openPreparedPiCheck() {
        if (updateBlocked) { selectedPage = "Updates"; return }
        selectedPage = manager.state.selected ? "Diagnostics" : "Devices"
    }
    function checkAccountDevice(device, route, authentication) {
        if (updateBlocked || manager.state.busy || manager.state.names.indexOf(device) < 0) return
        manager.selectDevice(device)
        manager.setRoute(route)
        manager.setAuthentication(authentication)
        selectedPage = "Diagnostics"
        manager.check("diagnostics")
    }
    visible: true
    width: 1280
    height: 900
    minimumWidth: 720
    minimumHeight: 600
    title: "CloudStick Direct Manager"
    readonly property bool dark: manager.state.theme === "Dark"
    property bool collapsed: width < 980
    property string selectedPage: "Home"
    property bool advancedOpen: false
    Ui.Theme { id: design; dark: win.dark }
    readonly property var designTheme: design
    font.family: design.family
    font.pixelSize: design.bodySize
    readonly property var data: manager.state.data
    readonly property color bg: design.bg
    readonly property color surface: design.surface
    readonly property color subtle: design.subtle
    readonly property color line: design.line
    readonly property color ink: design.ink
    readonly property color muted: design.muted
    readonly property color accent: design.accent
    readonly property color tint: design.tint
    readonly property bool narrow: width - sidebar.width < 800
    onClosing: close => { if (updates.state.installing || manager.state.websiteRestarting) close.accepted = false; else manager.close() }
    onActiveChanged: if (active) manager.resolveAppearance()
    function revealMainFocus() {
        var item = win.activeFocusItem
        if (!item || !scroll.visible) return
        var ancestor = item
        while (ancestor && ancestor !== scroll.contentItem) ancestor = ancestor.parent
        if (!ancestor) return
        var point = item.mapToItem(scroll, 0, 0)
        var target = scroll.contentY
        if (point.y < 12) target += point.y - 12
        else if (point.y + item.height > scroll.height - 12) target += point.y + item.height - scroll.height + 12
        scroll.contentY = Math.max(0, Math.min(target, scroll.contentHeight - scroll.height))
    }
    onActiveFocusItemChanged: Qt.callLater(revealMainFocus)
    onSelectedPageChanged: {
        if (updateBlocked && selectedPage !== "Updates") selectedPage = "Updates"
        scroll.contentY = 0
    }
    palette.window: bg
    palette.windowText: ink
    palette.base: surface
    palette.text: ink
    palette.button: subtle
    palette.buttonText: ink
    palette.highlight: accent
    palette.highlightedText: dark ? "#10243e" : "#ffffff"
    palette.mid: line
    palette.dark: muted
    color: bg
    function used(total, available) { return total == null || available == null ? null : (1 - available / total) * 100 }
    function pct(value) { return value == null ? "—" : value.toFixed(1) + "%" }
    function gib(value) { return (value / 1073741824).toFixed(1) }

    component Copy: Ui.Body { theme: design }
    component Icon: Ui.Icon { dark: win.dark; stroke: win.muted }
    component Action: Ui.Button { theme: design }
    component Card: Ui.Card { theme: design }
    component Choice: ColumnLayout {
        property string caption
        property alias model: combo.model
        property alias currentIndex: combo.currentIndex
        property alias controlName: combo.objectName
        signal chosen(string value)
        spacing: 7
        Copy { text: caption; color: win.muted; font.pixelSize: 14; Layout.fillWidth: true }
        Ui.Select {
            theme: design
            id: combo
            Layout.fillWidth: true; implicitHeight: 38
            Accessible.name: parent.caption
            onActivated: parent.chosen(currentText)
            font.family: design.family; font.pixelSize: 14
            leftPadding: 12; rightPadding: 30
            background: Rectangle { radius: 7; color: win.subtle; border.color: combo.activeFocus ? win.accent : win.line; border.width: combo.activeFocus ? 2 : 1 }
            indicator: Text { anchors.right: parent.right; anchors.rightMargin: 12; anchors.verticalCenter: parent.verticalCenter; text: "⌄"; color: win.muted; font.pixelSize: 18 }
        }
    }
    component Field: ColumnLayout {
        property string caption
        property string fieldKey
        spacing: 6
        Layout.fillWidth: true
        Copy { text: caption; color: win.muted; font.pixelSize: 14; Layout.fillWidth: true }
        Ui.Input {
            theme: design
            id: fieldInput
            background: Rectangle { radius: 7; color: win.surface; border.color: fieldInput.activeFocus ? win.accent : win.line; border.width: fieldInput.activeFocus ? 2 : 1 }
            objectName: "field_" + parent.fieldKey
            Layout.fillWidth: true; implicitHeight: 40
            Accessible.name: parent.caption
            text: manager.state.form[parent.fieldKey]
            selectByMouse: true; maximumLength: 256
            onTextEdited: manager.setField(parent.fieldKey, text)
            onActiveFocusChanged: if (activeFocus) enrollment.reveal(this)
        }
    }
    component Metric: Card {
        property string label
        property string value
        property string detail
        objectName: "metric_" + label
        property real progress: -1
        implicitHeight: 153
        ColumnLayout {
            anchors.fill: parent; anchors.margins: 18; spacing: 10
            RowLayout {
                Layout.fillWidth: true
                Copy { text: label; color: win.muted; font.pixelSize: 14; Layout.fillWidth: true }
                Icon { kind: label; stroke: win.accent; implicitWidth: 20; implicitHeight: 20 }
            }
            Copy { text: value; font.pixelSize: 30; font.weight: Font.DemiBold; font.letterSpacing: -0.8 }
            Rectangle {
                Layout.fillWidth: true; implicitHeight: 3; radius: 2; color: win.line
                Rectangle { width: parent.width * Math.max(0, progress) / 100; height: 3; radius: 2; color: win.accent }
            }
            Copy { text: detail; color: win.muted; font.pixelSize: 14; Layout.fillWidth: true }
        }
    }

    Rectangle {
        id: sidebar
        anchors.left: parent.left; anchors.top: parent.top; anchors.bottom: parent.bottom
        width: win.collapsed ? 76 : 218
        color: win.bg
        ColumnLayout {
            anchors.fill: parent; anchors.margins: 16; spacing: win.height < 720 ? 2 : 6
            RowLayout {
                Layout.topMargin: win.height < 720 ? 0 : 10; Layout.bottomMargin: win.height < 720 ? 12 : 31; spacing: 10
                Rectangle {
                    implicitWidth: 38; implicitHeight: 38; radius: 11; color: "#266add"
                    Icon { anchors.centerIn: parent; kind: "Root disk"; stroke: "#ffffff" }
                }
                ColumnLayout {
                    visible: !win.collapsed; spacing: 2
                    Copy { text: "CloudStick"; color: win.ink; font.pixelSize: 17; font.weight: Font.DemiBold }
                    Copy { text: "Direct Manager"; color: win.muted; font.pixelSize: 12; font.letterSpacing: 0.5 }
                }
            }
            Copy { visible: !win.collapsed && win.height >= 720; text: "WORKSPACE"; color: win.muted; font.pixelSize: 12; font.letterSpacing: 0.5; Layout.leftMargin: 10; Layout.bottomMargin: 8 }
            ScrollView {
                id: navigationScroll; Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                ColumnLayout { width: navigationScroll.availableWidth; spacing: win.height < 720 ? 2 : 6
            Repeater {
                model: ["Home", "Overview", "Devices", "Installation", "Files", "Backup", "Diagnostics", "Updates", "Settings", "Services", "Terminal"]
                delegate: Button {
                    id: nav
                    required property string modelData
                    Layout.fillWidth: true; implicitHeight: win.height < 720 ? 36 : 42
                    visible: ["Services", "Terminal"].indexOf(modelData) < 0 || win.advancedOpen || win.selectedPage === modelData
                    objectName: "nav" + modelData
                    Accessible.name: modelData
                    enabled: !updates.state.installing && !updates.state.recovery
                    onClicked: {
                        if (modelData === "Terminal" && accountTerminal.item) accountTerminal.item.setupGuide = false
                        win.selectedPage = modelData
                    }
                    ToolTip.visible: hovered && win.collapsed
                    ToolTip.text: modelData
                    background: Rectangle { radius: 8; color: win.selectedPage === nav.modelData ? win.tint : nav.hovered ? win.surface : "transparent"; border.color: nav.activeFocus ? "#77baff" : "transparent" }
                    contentItem: RowLayout {
                        spacing: 12
                        Icon { kind: nav.modelData; stroke: win.selectedPage === nav.modelData ? win.accent : win.muted; Layout.alignment: Qt.AlignHCenter }
                        Copy { visible: !win.collapsed; text: nav.modelData; color: win.ink; font.pixelSize: 14; Layout.fillWidth: true }
                    }
                }
            }
            Action { objectName: "advancedNavigation"; text: win.collapsed ? "···" : "Advanced tools"; Layout.fillWidth: true; onClicked: win.advancedOpen = !win.advancedOpen }
                }
            }
            Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: win.line }
            Copy { visible: !win.collapsed; text: "CloudStick Direct"; color: win.muted; font.pixelSize: 14; lineHeight: 1.6; Layout.topMargin: win.height < 720 ? 0 : 10; Layout.bottomMargin: win.height < 720 ? 0 : 8 }
            Button {
                id: collapseControl
                objectName: "collapseButton"; Layout.fillWidth: true; implicitHeight: 36
                Accessible.name: "Toggle sidebar collapse"
                onClicked: win.collapsed = !win.collapsed
                ToolTip.visible: hovered; ToolTip.text: win.collapsed ? "Expand sidebar" : "Collapse sidebar"
                background: Rectangle { radius: 8; color: collapseControl.hovered ? "#243f63" : "transparent"; border.color: collapseControl.activeFocus ? "#77baff" : win.line }
                contentItem: RowLayout {
                    Icon { kind: "collapse"; stroke: win.muted; Layout.alignment: Qt.AlignHCenter }
                    Copy { visible: !win.collapsed; text: "Collapse sidebar"; color: win.muted; font.pixelSize: 14; Layout.fillWidth: true }
                }
            }
        }
    }
    Item {
        anchors.left: sidebar.right; anchors.right: parent.right; anchors.top: parent.top; anchors.bottom: parent.bottom
        Rectangle {
            id: header
            enabled: !updates.state.installing && !updates.state.recovery
            width: parent.width; height: 80; color: win.surface
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: win.line }
            RowLayout {
                anchors.fill: parent; anchors.leftMargin: 26; anchors.rightMargin: 26; spacing: 10
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 4
                    Copy { text: "MANAGER / " + win.selectedPage.toUpperCase(); font.pixelSize: 14; font.letterSpacing: 1.4; color: win.muted }
                    Copy { text: win.selectedPage === "Home" ? "Welcome to CloudStick" : win.selectedPage; font.pixelSize: win.narrow ? 15 : 18; font.weight: Font.DemiBold }
                }
                Action { objectName: "reloadButton"; text: "Reload"; Accessible.name: "Reload local registry"; onClicked: manager.reload() }
                Action { objectName: "themeButton"; text: win.dark ? "Light" : "Dark"; Accessible.name: "Switch Light Dark theme"; onClicked: manager.setAppearance(win.dark ? "Light" : "Dark") }
            }
        }
        Loader {
            anchors.top: header.bottom; anchors.bottom: parent.bottom
            anchors.left: parent.left; anchors.right: parent.right
            id: accountTerminal
            visible: win.selectedPage === "Terminal" || win.selectedPage === "Account setup"
            active: terminalAvailable
            Component.onCompleted: if (terminalAvailable) setSource("Terminal.qml", {shell: win, controller: terminalController, names: Qt.binding(() => manager.state.names)})
        }
        Connections {
            target: terminalController
            function onVerifyRequested(device, route, authentication) {
                win.checkAccountDevice(device, route, authentication)
            }
        }
        Loader {
            anchors.top: header.bottom; anchors.bottom: parent.bottom
            anchors.left: parent.left; anchors.right: parent.right
            visible: win.selectedPage === "Files"
            Component.onCompleted: setSource("Files.qml", {shell: win, controller: filesController, names: Qt.binding(() => manager.state.names)})
        }
        Loader {
            anchors.top: header.bottom; anchors.bottom: parent.bottom
            anchors.left: parent.left; anchors.right: parent.right
            visible: win.selectedPage === "Installation"
            Component.onCompleted: setSource("Installation.qml", {shell: win, controller: installationController, managerBridge: manager})
        }
        Copy {
            anchors.top: header.bottom; anchors.left: parent.left; anchors.right: parent.right
            anchors.margins: 26
            visible: (win.selectedPage === "Terminal" || win.selectedPage === "Account setup") && !terminalAvailable
            text: win.selectedPage === "Account setup"
                ? "Guided account setup is unavailable because Qt WebEngine is missing. You can still run device diagnostics."
                : "The terminal is unavailable because Qt WebEngine is missing."
            wrapMode: Text.Wrap
        }
        Flickable {
            id: scroll
            visible: win.selectedPage !== "Terminal" && win.selectedPage !== "Account setup" && win.selectedPage !== "Files" && win.selectedPage !== "Installation"
            objectName: "overviewScroll"
            anchors.top: header.bottom; anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right
            contentWidth: width; contentHeight: page.implicitHeight + 48
            clip: true; boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
            ColumnLayout {
                id: page
                x: 26; y: 24; width: scroll.width - 52; spacing: 20
                Rectangle {
                    visible: ["Overview", "Devices", "Services", "Diagnostics"].indexOf(win.selectedPage) >= 0
                    Layout.fillWidth: true; implicitHeight: notice.implicitHeight + 26; radius: 9
                    color: win.tint
                    border.color: win.line
                    ColumnLayout {
                        id: notice
                        anchors.left: parent.left; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; anchors.margins: 16; spacing: 5
                        Copy { Layout.fillWidth: true; text: manager.state.hasReport ? "LAST-READ SNAPSHOT · NOT LIVE" : "NO CURRENT READING"; font.pixelSize: 14; font.weight: Font.Bold; color: win.accent }
                        Copy { Layout.fillWidth: true; text: manager.state.status; color: win.muted; font.pixelSize: 14 }
                    }
                }
                RowLayout {
                    visible: win.selectedPage !== "Home"
                    Layout.fillWidth: true
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 5
                        Copy { text: win.selectedPage; font.pixelSize: 28; font.weight: Font.DemiBold; font.letterSpacing: -0.7 }
                        Copy { text: win.selectedPage === "Overview" ? "A clear view of your device and managed units." : win.selectedPage === "Devices" ? "Manage independently verified identities and explicit read-only checks." : win.selectedPage === "Settings" ? "Appearance preferences for this laptop." : win.selectedPage === "Backup" ? "Protect your files with independent cloud backup." : win.selectedPage === "Diagnostics" ? "Understand what works and what needs attention." : win.selectedPage === "Services" ? "Advanced read-only service information." : "Check compatible releases and update this laptop. Device updates require separate approval."; color: win.muted; font.pixelSize: 14; Layout.fillWidth: true }
                    }
                    Copy { text: manager.state.busy ? "CHECKING" : "NOT LIVE"; color: win.muted; font.pixelSize: 14; font.letterSpacing: 1.2 }
                }
                ColumnLayout {
                    visible: win.selectedPage === "Home"; Layout.fillWidth: true; spacing: 20
                    Copy { text: "Your files. Your CloudStick."; font.pixelSize: 28; font.weight: Font.DemiBold; Layout.fillWidth: true }
                    Copy { text: "Set up a new device or pick up where you left off."; color: win.muted; Layout.fillWidth: true }
                    GridLayout { Layout.fillWidth: true; columns: win.narrow ? 1 : 2; columnSpacing: 12; rowSpacing: 12
                        Repeater { model: [
                            {title:"Install a new CloudStick", detail:"Prepare a Raspberry Pi SD card", page:"Installation", primary:true},
                            {title:"Manage my devices", detail:"Connect and check your CloudStick", page:"Devices"},
                            {title:"Configure backup", detail:"Connect Filen and protect your files", page:"Backup"},
                            {title:"Run diagnostics", detail:"Read device checks and next steps", page:"Diagnostics"},
                            {title:"Software updates", detail:"Check compatible releases and update this laptop", page:"Updates"}]
                            delegate: Card { required property var modelData; Layout.fillWidth: true; implicitHeight: homeItem.implicitHeight + 32
                                ColumnLayout { id: homeItem; anchors.fill: parent; anchors.margins: 16; spacing: 8
                                    Copy { text: modelData.title; font.pixelSize: 19; font.weight: Font.DemiBold; Layout.fillWidth: true }
                                    Copy { text: modelData.detail; color: win.muted; Layout.fillWidth: true }
                                    Action { text: modelData.primary ? "Get started" : "Open"; emphasis: !!modelData.primary; Accessible.name: modelData.title; onClicked: { if (modelData.page === "Accounts") win.openAccountSetup(); else win.selectedPage = modelData.page } }
                                }
                            }
                        }
                    }
                }
                Card {
                    visible: win.selectedPage === "Updates"
                    Layout.fillWidth: true; implicitHeight: updatePanel.implicitHeight + 48
                    ProductRelease { id: updatePanel; theme: design; anchors.fill: parent; anchors.margins: 24 }
                }
                Card {
                    visible: ["Backup", "Diagnostics", "Services"].indexOf(win.selectedPage) >= 0
                    Layout.fillWidth: true; implicitHeight: deviceTools.implicitHeight + 40
                    ColumnLayout { id: deviceTools; anchors.fill: parent; anchors.margins: 20; spacing: 16
                        Choice { caption: "Your CloudStick"; Layout.fillWidth: true; model: manager.state.names; currentIndex: model.indexOf(manager.state.selected); onChosen: value => manager.selectDevice(value) }
                        Ui.Message { theme: design; Layout.fillWidth: true; text: manager.state.hasReport ? "Last-read results only. Run a new check after reconnecting or changing the device." : "No check has run for this selection. Nothing connects automatically." }
                        Flow { Layout.fillWidth: true; spacing: 10
                            Action { objectName: "pageReadStatus"; text: win.selectedPage === "Diagnostics" ? "Run diagnostics" : "Read device status"; emphasis: true; enabled: manager.state.canCheck; onClicked: manager.check(win.selectedPage === "Diagnostics" ? "diagnostics" : "monitoring") }
                            Action { text: "Connection settings"; onClicked: win.selectedPage = "Devices" }
                            BusyIndicator { visible: manager.state.busy; running: visible; width: 32; height: 32 }
                            Action { visible: manager.state.canCancel; text: "Cancel check"; onClicked: manager.cancel() }
                        }
                        Copy { Layout.fillWidth: true; text: manager.state.status; color: win.muted }
                        ColumnLayout { visible: win.selectedPage === "Backup"; Layout.fillWidth: true; spacing: 12
                            Copy { text: "Automatic Filen backup"; font.pixelSize: 19; font.weight: Font.DemiBold; Layout.fillWidth: true }
                            Copy { Layout.fillWidth: true; text: "Backup runs on the Pi independently of the website. Connect your account, confirm a separate private destination, then approve uploads. If this Pi is already connected, preserve its account and backup history." }
                            Action { objectName: "backupAccountSetup"; text: "Open backup setup"; onClicked: win.openAccountSetup() }
                            Copy { Layout.fillWidth: true; text: "A running service is not proof of a completed backup. Verify a synthetic file in the intended cloud folder and compare the downloaded copy."; color: win.muted }
                        }
                        ColumnLayout { visible: win.selectedPage === "Diagnostics"; Layout.fillWidth: true; spacing: 12
                            Copy { objectName: "installationStatusTitle"; text: manager.state.installationStage.title; font.pixelSize: 19; font.weight: Font.DemiBold; Layout.fillWidth: true }
                            Copy { Layout.fillWidth: true; text: manager.state.installationStage.detail }
                            Action { objectName: "continueVerifiedSetup"; text: "Continue to account setup"; visible: manager.state.installationStage.canContinue; enabled: manager.state.canCheck; onClicked: win.openAccountSetup() }
                            Copy { text: "Your setup results"; font.pixelSize: 19; font.weight: Font.DemiBold; Layout.fillWidth: true }
                            Copy { Layout.fillWidth: true; text: manager.state.configuredWebsite ? "Configured website: " + manager.state.configuredWebsite + "\nUse the website login you chose during setup. Your Pi and cloud passwords are separate. External reachability has not been tested here." : "No public website address was verified in the last check. You can keep CloudStick private; use guided account setup if you want public access." }
                            Action { text: "Open configured website"; visible: !!manager.state.configuredWebsite; onClicked: manager.openConfiguredWebsite() }
                            Copy { Layout.fillWidth: true; text: manager.state.diagnosticReceipt ? "Last received: " + manager.state.diagnosticReceipt + ". This is a snapshot, not live monitoring." : "Run diagnostics to check this CloudStick."; color: win.muted }
                            Repeater { model: manager.state.diagnosticRows || []
                                delegate: ColumnLayout { required property var modelData; Layout.fillWidth: true; spacing: 4
                                    Copy { Layout.fillWidth: true; text: modelData.title + " · " + modelData.state; font.weight: Font.DemiBold }
                                    Copy { Layout.fillWidth: true; text: modelData.detail; color: win.muted }
                                    Action {
                                        objectName: "diagnosticReviewTailscale"
                                        visible: (modelData.action || "") === "tailscale-signin"
                                        enabled: terminalAvailable && manager.state.canCheck
                                        text: terminalAvailable ? "Review and connect Tailscale" : "Tailscale setup unavailable"
                                        onClicked: win.openAccountSetup("tailscale")
                                    }
                                }
                            }
                            Copy { visible: !!manager.state.diagnosticVersion; Layout.fillWidth: true; text: "Installed Pi component: " + manager.state.diagnosticVersion }
                            Action {
                                objectName: "exportDiagnostics"
                                text: "Preview support report"
                                enabled: manager.state.canExportDiagnostics && !win.updateBlocked
                                onClicked: {
                                    supportReport.preview = manager.previewDiagnostics()
                                    supportReport.showJson = false
                                    supportReport.feedback = ""
                                    supportReport.open()
                                }
                            }
                            Copy { Layout.fillWidth: true; text: "The support report includes check results and resource readings. It excludes names, addresses, files, passwords and logs."; color: win.muted }
                            Action { text: "Open detailed Overview"; onClicked: win.selectedPage = "Overview" }
                        }
                        ColumnLayout { visible: win.selectedPage === "Services"; Layout.fillWidth: true; spacing: 12
                            Copy { text: "Service readings"; font.pixelSize: 19; font.weight: Font.DemiBold; Layout.fillWidth: true }
                            Copy { Layout.fillWidth: true; text: "Read the device status to check its services. To restart an active website, select Local or Tailscale and use your existing SSH key in Devices."; color: win.muted }
                            Action { objectName: "reviewWebsiteRestart"; text: "Review website restart"; enabled: !!manager.state.websiteApproval
                                onClicked: {
                                    websiteRestart.approval = manager.state.websiteApproval
                                    websiteRestart.device = manager.state.selected
                                    websiteRestart.open()
                                }
                            }
                            Copy { Layout.fillWidth: true; text: manager.state.websiteResult; visible: !!text }
                            Action { text: "Open account setup"; onClicked: win.openAccountSetup() }
                            Repeater { model: win.data.services || []
                                delegate: RowLayout { required property var modelData; Layout.fillWidth: true
                                    Copy { text: modelData.label; Layout.fillWidth: true }
                                    Copy { text: modelData.health + " · " + modelData.state; color: manager.state.serviceColors[modelData.tag] || win.muted }
                                }
                            }
                        }
                    }
                }
                Card {
                    visible: win.selectedPage === "Settings"
                    Layout.fillWidth: true; implicitHeight: settings.implicitHeight + 40
                    ColumnLayout { id: settings; anchors.fill: parent; anchors.margins: 20; spacing: 16
                        Copy { text: "Appearance"; font.pixelSize: 18 }
                        Choice { Layout.fillWidth: true; caption: "Theme"; controlName: "appearanceChoice"; model: ["Light", "Dark", "Follow system"]; currentIndex: model.indexOf(manager.state.appearance); onChosen: value => manager.setAppearance(value) }
                        Copy { Layout.fillWidth: true; text: "Follow system resolves on startup, explicit selection and window focus. Valid readings and connection choices are retained."; color: win.muted }
                        Action { text: "Resolve system appearance"; onClicked: manager.resolveAppearance() }
                    }
                }
                Card {
                    visible: win.selectedPage === "Devices"
                    Layout.fillWidth: true; implicitHeight: devices.implicitHeight + 40
                    ColumnLayout { id: devices; anchors.fill: parent; anchors.margins: 20; spacing: 14
                        Action { objectName: "addDevice"; text: "Add Device"; emphasis: true; enabled: !manager.state.busy; onClicked: manager.openEnrollment() }
                        Copy { Layout.fillWidth: true; text: "Ctrl / Shift selects several devices. Checks require exactly one selection."; color: win.muted; font.pixelSize: 14 }
                        Repeater { model: manager.state.rows
                            delegate: Button {
                                id: deviceRow
                                required property var modelData
                                objectName: "device_" + modelData.name
                                Layout.fillWidth: true; implicitHeight: rowText.implicitHeight + 24
                                Accessible.name: modelData.name + ", " + modelData.receipt
                                Accessible.role: Accessible.CheckBox
                                Accessible.checkable: true
                                Accessible.checked: manager.state.selection.indexOf(modelData.name) >= 0
                                background: Rectangle { radius: 8; color: manager.state.selection.indexOf(deviceRow.modelData.name) >= 0 ? win.tint : win.subtle; border.color: deviceRow.activeFocus ? win.accent : win.line }
                                contentItem: ColumnLayout { id: rowText; spacing: 5
                                    Copy { text: deviceRow.modelData.name; Layout.fillWidth: true; font.weight: Font.DemiBold }
                                    Copy { text: deviceRow.modelData.receipt; Layout.fillWidth: true; color: win.muted; font.pixelSize: 14 }
                                }
                                onClicked: manager.selectRow(modelData.name, (deviceRow.modifiers & Qt.ControlModifier) !== 0, (deviceRow.modifiers & Qt.ShiftModifier) !== 0)
                                // Mouse and keyboard modifiers are captured without handling the click twice.
                                property int modifiers: 0
                                TapHandler { acceptedButtons: Qt.LeftButton; onPressedChanged: if (pressed) deviceRow.modifiers = point.modifiers }
                                Keys.onPressed: event => { deviceRow.modifiers = event.modifiers }
                            }
                        }
                        Copy { Layout.fillWidth: true; text: manager.state.details; font.pixelSize: 14 }
                        GridLayout { Layout.fillWidth: true; columns: win.narrow ? 1 : 2
                            Choice { Layout.fillWidth: true; caption: "Connection route"; model: ["automatic", "local", "tailscale"]; currentIndex: model.indexOf(manager.state.mode); onChosen: value => manager.setRoute(value) }
                            Choice { Layout.fillWidth: true; caption: "SSH sign-in · session only"; model: manager.state.authChoices; currentIndex: model.indexOf(manager.state.authentication); onChosen: value => manager.setAuthentication(value) }
                        }
                        Copy { Layout.fillWidth: true; text: "Password is asked only for an explicit check by the existing masked helper and never saved. One prompt per route (at most two); up to 60 extra seconds per route. No keys are configured or unlocked."; color: win.muted; font.pixelSize: 14 }
                        Flow { Layout.fillWidth: true; spacing: 8
                            Action { objectName: "testConnection"; text: "Test connection"; enabled: manager.state.canCheck; onClicked: manager.check("connection") }
                            Action { objectName: "testCompatibility"; text: "Check compatibility"; enabled: manager.state.canCheck; onClicked: manager.check("compatibility") }
                            Action { text: "Read status"; enabled: manager.state.canCheck; onClicked: manager.check("monitoring") }
                            Action { text: "View Overview"; onClicked: win.selectedPage = "Overview" }
                            Action { text: "Cancel check"; visible: manager.state.canCancel; onClicked: manager.cancel() }
                        }
                        Copy { text: "Optional private Tailscale address"; font.pixelSize: 14; color: win.muted }
                        TextField { id: privateAddress; objectName: "privateAddress"; Layout.fillWidth: true; text: manager.state.privateAddress; enabled: manager.state.canCheck; maximumLength: 256; Accessible.name: "Optional private Tailscale address" }
                        Action { objectName: "savePrivateAddress"; text: "Save private address"; enabled: manager.state.canCheck; onClicked: manager.savePrivateAddress(privateAddress.text) }
                        Copy { Layout.fillWidth: true; text: "Saving an address does not connect or configure Tailscale. Saved addresses remain unverified until an explicit test."; color: win.muted; font.pixelSize: 14 }
                        Copy { objectName: "deviceResult"; Layout.fillWidth: true; text: manager.state.result; font.pixelSize: 14 }
                    }
                }
                ColumnLayout {
                    visible: win.selectedPage === "Overview"
                    Layout.fillWidth: true; spacing: 20
                    Card {
                        Layout.fillWidth: true; implicitHeight: connection.implicitHeight + 36
                        GridLayout {
                            id: connection
                            anchors.fill: parent; anchors.margins: 18
                            columns: win.narrow ? 1 : 2; uniformCellWidths: true; columnSpacing: 14; rowSpacing: 14
                            Choice { Layout.fillWidth: true; caption: "SELECTED DEVICE"; controlName: "deviceChoice"; model: manager.state.names; currentIndex: model.indexOf(manager.state.selected); onChosen: value => manager.selectDevice(value) }
                            Choice { Layout.fillWidth: true; caption: "ROUTE"; controlName: "routeChoice"; model: ["automatic", "local", "tailscale"]; currentIndex: model.indexOf(manager.state.mode); onChosen: value => manager.setRoute(value) }
                            Choice { Layout.fillWidth: true; caption: "AUTHENTICATION"; controlName: "authChoice"; model: manager.state.authChoices; currentIndex: model.indexOf(manager.state.authentication); onChosen: value => manager.setAuthentication(value) }
                            Action { objectName: "refreshStatus"; Layout.columnSpan: 1; Layout.fillWidth: win.narrow; Layout.alignment: Qt.AlignBottom; implicitHeight: 38; enabled: manager.state.canCheck; text: "Refresh status"; onClicked: manager.check("monitoring") }
                            Copy { Layout.columnSpan: win.narrow ? 1 : 2; Layout.fillWidth: true; text: "Explicit read-only checks · no automatic connection · password uses the existing masked helper"; color: win.muted; font.pixelSize: 14 }
                            Action { visible: manager.state.canCancel; text: "Cancel check"; onClicked: manager.cancel() }

                        }
                    }
                    GridLayout {
                        Layout.fillWidth: true; columns: win.narrow ? 2 : 4; columnSpacing: 14; rowSpacing: 14
                        Metric { Layout.fillWidth: true; Layout.preferredWidth: 1; label: "CPU"; value: win.pct(win.data.cpu_percent); detail: win.data.cpu_percent == null ? "Utilization unavailable" : "Last-read utilization"; progress: win.data.cpu_percent == null ? -1 : win.data.cpu_percent }
                        Metric { Layout.fillWidth: true; Layout.preferredWidth: 1; label: "RAM"; value: win.pct(win.used(win.data.memory_total_bytes, win.data.memory_available_bytes)); detail: win.data.memory_total_bytes != null ? win.gib(win.data.memory_total_bytes - win.data.memory_available_bytes) + " / " + win.gib(win.data.memory_total_bytes) + " GiB used" : "Memory unavailable"; progress: win.data.memory_total_bytes != null ? win.used(win.data.memory_total_bytes, win.data.memory_available_bytes) : -1 }
                        Metric { Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Root disk"; value: win.pct(win.used(win.data.root_total_bytes, win.data.root_available_bytes)); detail: win.data.root_total_bytes != null ? win.gib(win.data.root_total_bytes - win.data.root_available_bytes) + " / " + win.gib(win.data.root_total_bytes) + " GiB · root filesystem" : "Root filesystem unavailable"; progress: win.data.root_total_bytes != null ? win.used(win.data.root_total_bytes, win.data.root_available_bytes) : -1 }
                        Metric { Layout.fillWidth: true; Layout.preferredWidth: 1; label: "Temperature"; value: win.data.temperature_c == null ? "—" : win.data.temperature_c.toFixed(1) + " °C"; detail: win.data.temperature_c == null ? "Temperature unavailable" : "Last-read sensor value" }
                    }
                    GridLayout {
                        Layout.fillWidth: true; columns: win.narrow ? 1 : 2; columnSpacing: 20; rowSpacing: 20
                        Card {
                            Layout.fillWidth: true; Layout.preferredWidth: 3; implicitHeight: services.implicitHeight + 40
                            ColumnLayout {
                                id: services
                                anchors.fill: parent; anchors.margins: 20; spacing: 13
                                RowLayout { Layout.fillWidth: true; Copy { text: "Service health"; font.pixelSize: 16; font.weight: Font.DemiBold; Layout.fillWidth: true } Copy { text: manager.state.hasReport ? "LAST-READ" : "UNKNOWN"; color: win.accent; font.pixelSize: 14; font.weight: Font.Bold } }
                                Copy { Layout.fillWidth: true; text: "Managed units · state labels only"; color: win.muted; font.pixelSize: 14 }
                                Repeater {
                                    model: win.data.services
                                    delegate: ColumnLayout {
                                        required property var modelData
                                        readonly property color statusColor: manager.state.serviceColors[modelData.tag] || manager.state.serviceColors.unknown
                                        Layout.fillWidth: true; spacing: 10
                                        Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: win.line }
                                        RowLayout {
                                            Layout.fillWidth: true; spacing: 10
                                            Rectangle { objectName: "serviceDot_" + modelData.label; implicitWidth: 6; implicitHeight: 6; radius: 3; color: statusColor }
                                            Copy { text: modelData.label; font.pixelSize: 14; Layout.fillWidth: true }
                                            Copy { objectName: "serviceStatus_" + modelData.label; text: modelData.state + " · " + modelData.health; font.pixelSize: 14; color: statusColor }
                                        }
                                    }
                                }
                            }
                        }
                        Card {
                            Layout.fillWidth: true; Layout.preferredWidth: 2; Layout.alignment: Qt.AlignTop; implicitHeight: system.implicitHeight + 40
                            ColumnLayout {
                                id: system
                                anchors.fill: parent; anchors.margins: 20; spacing: 17
                                Copy { text: "System information"; font.pixelSize: 16; font.weight: Font.DemiBold }
                                Repeater {
                                    model: [
                                        {label: "Uptime", value: win.data.uptime_seconds == null ? "Unavailable" : win.data.uptime_seconds + " seconds · last read"},
                                        {label: "Boot target", value: win.data.boot_target || "Unavailable"},
                                        {label: "Manager receipt (UTC)", value: win.data.last_refreshed || "Unavailable"},
                                        {label: "Virtual USB capacity", value: win.data.virtual_usb || "Unavailable"}
                                    ]
                                    delegate: ColumnLayout {
                                        required property var modelData
                                        Layout.fillWidth: true; spacing: 6
                                        Copy { text: modelData.label; color: win.muted; font.pixelSize: 14 }
                                        Copy { text: modelData.value; Layout.fillWidth: true; font.pixelSize: 14; font.weight: Font.Medium }
                                    }
                                }
                                Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: win.line }
                                Copy { Layout.fillWidth: true; text: "Root disk reports the operating-system filesystem. It is separate from virtual USB storage."; color: win.muted; font.pixelSize: 14; lineHeight: 1.4 }
                            }
                        }
                    }
                    Card {
                        Layout.fillWidth: true; implicitHeight: history.implicitHeight + 40
                        ColumnLayout {
                            id: history
                            anchors.fill: parent; anchors.margins: 20; spacing: 16
                            RowLayout { Layout.fillWidth: true; Copy { text: "Performance history"; font.pixelSize: 16; font.weight: Font.DemiBold; Layout.fillWidth: true } Copy { text: "NO STORED HISTORY"; color: win.muted; font.pixelSize: 14 } }
                            RowLayout {
                                Layout.fillWidth: true; spacing: 18
                                Rectangle { implicitWidth: 52; implicitHeight: 52; radius: 13; color: win.tint; Icon { anchors.centerIn: parent; kind: "history"; stroke: win.accent; width: 28; height: 28 } }
                                ColumnLayout {
                                    Layout.fillWidth: true; spacing: 6
                                    Copy { text: "A snapshot, without a timeline"; font.pixelSize: 14; font.weight: Font.Medium; Layout.fillWidth: true }
                                    Copy { text: "The current backend has no performance history. No chart or past readings are generated."; color: win.muted; font.pixelSize: 14; lineHeight: 1.4; Layout.fillWidth: true }
                                }
                            }
                        }
                    }
                    Copy { Layout.fillWidth: true; text: "READ-ONLY MANAGER   ·   Snapshot receipt time is not measurement time"; color: win.muted; font.pixelSize: 14; horizontalAlignment: Text.AlignHCenter }
                }
            }
        }
    }
    Ui.Dialog {
        id: supportReport
        objectName: "supportReportPreview"
        theme: design
        parent: Overlay.overlay
        anchors.centerIn: parent
        modal: true
        width: Math.min(650, win.width - 40)
        height: Math.min(520, win.height - 40)
        title: "Support report preview"
        property var preview: ({})
        property bool showJson: false
        property string feedback: ""
        onClosed: preview = ({})
        contentItem: ScrollView {
            id: reportScroll
            clip: true
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            TextArea {
                objectName: "supportReportText"
                width: reportScroll.availableWidth
                readOnly: true
                selectByMouse: true
                wrapMode: TextEdit.Wrap
                textFormat: TextEdit.PlainText
                color: win.ink
                text: (supportReport.showJson ? supportReport.preview.document : supportReport.preview.summary)
                      || "Run diagnostics again to prepare a report."
            }
        }
        footer: ColumnLayout {
            Copy { visible: !!text; Layout.fillWidth: true; text: supportReport.feedback }
            RowLayout {
                Layout.fillWidth: true
                Action { text: supportReport.showJson ? "View summary" : "View JSON"; enabled: !!supportReport.preview.token; onClicked: supportReport.showJson = !supportReport.showJson }
                Item { Layout.fillWidth: true }
                Action { text: "Cancel"; onClicked: supportReport.close() }
                Action {
                    objectName: "saveReviewedDiagnostics"
                    text: "Save report"
                    emphasis: true
                    enabled: !!supportReport.preview.token && manager.state.canExportDiagnostics && !win.updateBlocked
                    onClicked: {
                        if (manager.exportDiagnostics(supportReport.preview.token)) supportReport.close()
                        else supportReport.feedback = manager.state.status
                    }
                }
            }
        }
    }
    Ui.Dialog {
        id: websiteRestart
        objectName: "websiteRestartConsent"
        theme: design
        parent: Overlay.overlay
        anchors.centerIn: parent
        modal: true
        width: Math.min(480, win.width - 36)
        contentWidth: width - leftPadding - rightPadding
        property string approval: ""
        property string device: ""
        title: "Restart website on " + device
        standardButtons: Dialog.Ok | Dialog.Cancel
        contentItem: Item {
            implicitHeight: restartText.implicitHeight
            Copy {
                id: restartText
                width: websiteRestart.contentWidth
                text: "The website will briefly be unavailable. CloudStick will check that the password prompt responds after the restart."
            }
        }
        onAccepted: manager.restartWebsite(approval)
    }
    Dialog {
        id: enrollment
        objectName: "enrollmentDialog"
        parent: Overlay.overlay
        x: (parent.width - width) / 2; y: (parent.height - height) / 2
        width: Math.min(660, win.width - 40); height: Math.min(690, win.height - 40)
        modal: true; closePolicy: Popup.CloseOnEscape
        visible: manager.state.wizard
        title: ["1. Connection details", "2. Verify server identity", "3. Review and save"][manager.state.step]
        onClosed: if (manager.state.wizard) manager.closeEnrollment()
        background: Rectangle { color: win.bg; radius: 14; border.color: win.line }
        function reveal(item) {
            var p = item.mapToItem(wizardBody, 0, 0)
            if (p.y < wizardScroll.contentY) wizardScroll.contentY = p.y
            else if (p.y + item.height > wizardScroll.contentY + wizardScroll.height)
                wizardScroll.contentY = Math.min(wizardScroll.contentHeight - wizardScroll.height, p.y + item.height - wizardScroll.height + 8)
        }
        header: Copy { text: enrollment.title; padding: 20; font.pixelSize: 20; font.weight: Font.DemiBold }
        contentItem: Flickable {
            id: wizardScroll
            objectName: "enrollmentScroll"
            clip: true; contentWidth: width; contentHeight: wizardBody.implicitHeight
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
            ColumnLayout {
                id: wizardBody
                width: wizardScroll.width - 12; spacing: 14
                ColumnLayout {
                    visible: manager.state.step === 0; Layout.fillWidth: true; spacing: 12
                    Copy { Layout.fillWidth: true; text: "Registration is offline. Enter an address and SSH account. Choose sign-in on Overview or Devices before an explicit check."; font.pixelSize: 14 }
                    Action { objectName: "discoverButton"; text: "Find devices on my network"; enabled: !manager.state.busy; onClicked: manager.discover() }
                    Copy { Layout.fillWidth: true; text: "Discovery candidates are untrusted SSH services, not confirmed Raspberry Pis. Manual entry is always available."; color: win.muted; font.pixelSize: 14 }
                    ComboBox { id: candidate; objectName: "candidateChoice"; Layout.fillWidth: true; model: manager.state.candidates; currentIndex: -1; Accessible.name: "Untrusted SSH service candidates" }
                    Action { text: "Use selected candidate"; enabled: !manager.state.busy && candidate.currentIndex >= 0; onClicked: manager.useCandidate(candidate.currentIndex) }
                    Field { caption: "Device name"; fieldKey: "name" }
                    Field { caption: "Local IP address or hostname"; fieldKey: "host" }
                    Field { caption: "SSH username"; fieldKey: "username" }
                    Field { caption: "SSH port"; fieldKey: "port" }
                    Field { caption: "Optional private Tailscale address"; fieldKey: "tailscale" }
                }
                ColumnLayout {
                    visible: manager.state.step === 1; Layout.fillWidth: true; spacing: 12
                    Copy { Layout.fillWidth: true; text: "Obtain the PUBLIC Ed25519 host key and SHA256 fingerprint from an independent trusted console or administrator. Never paste a private key or password. No keyscan or connection occurs here."; font.pixelSize: 14 }
                    Field { caption: "Ed25519 public host key (ssh-ed25519 …)"; fieldKey: "public_key" }
                    Field { caption: "Independently confirmed SHA256 fingerprint"; fieldKey: "expected" }
                    Copy { Layout.fillWidth: true; text: manager.state.preview; font.pixelSize: 14 }
                    Action { text: "Preview derived fingerprint"; onClicked: manager.previewFingerprint() }
                    CheckBox { objectName: "trustAcknowledgment"; Layout.fillWidth: true; text: "I checked the fingerprint independently"; checked: manager.state.form.acknowledged; onToggled: manager.acknowledge(checked); onActiveFocusChanged: if (activeFocus) enrollment.reveal(this) }
                    Copy { Layout.fillWidth: true; text: "The derived preview is not independent evidence and never fills the expected fingerprint."; color: win.muted; font.pixelSize: 14 }
                }
                ColumnLayout {
                    visible: manager.state.step === 2; Layout.fillWidth: true; spacing: 14
                    Copy { Layout.fillWidth: true; text: manager.state.review; font.pixelSize: 14 }
                    Copy { Layout.fillWidth: true; text: "Save registers this identity locally. It does not connect, test or authorize installation. The optional private address is saved separately; a failure there leaves the device registered and the private address unsaved."; font.pixelSize: 14; color: win.muted }
                }
                Copy { Layout.fillWidth: true; text: manager.state.feedback; font.pixelSize: 14; color: win.accent }
                Item { implicitHeight: 12 }
            }
        }
        footer: RowLayout {
            spacing: 10
            Action { text: "Back"; enabled: manager.state.step > 0 && !manager.state.busy; onClicked: manager.previousEnrollment() }
            Item { Layout.fillWidth: true }
            Action { objectName: "closeEnrollment"; text: "Close"; onClicked: manager.closeEnrollment() }
            Action { objectName: "advanceEnrollment"; text: manager.state.step === 2 ? "Save device" : "Next"; emphasis: true; enabled: !manager.state.busy; onClicked: { manager.advanceEnrollment(); wizardScroll.contentY = 0 } }
        }
    }
}
