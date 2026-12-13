import QtQuick
import QtQuick.Controls
import QtQuick.Dialogs as Dialogs
import QtQuick.Layouts
import "ui" as Ui

ApplicationWindow {
    id: win
    objectName: "managerWindow"
    readonly property bool canOpenAccountTools: !updateBlocked
    readonly property bool updateBlocked: updates.operationsBlocked
    onUpdateBlockedChanged: if (updateBlocked) Qt.callLater(function() { if (win.updateBlocked) win.selectedPage = "Updates" })
    property string journey: ""
    property string journeyKey: ""
    property bool linksOnly: false
    readonly property bool guiding: selectedPage === "Installation" && journey !== ""
    function showStep(step) {
        if (updateBlocked || installationController.state.busy || accounts.state.writing) return
        if (step !== "find" && (!accounts.state.testKey || manager.state.identityIssue)) return
        journeyKey = step === "find" ? "" : accounts.state.testKey
        journey = step
        selectedPage = "Installation"
        if (step !== "finish") linksOnly = false
        if (journeyKey && step !== "finish" && (step !== "check" || !checklist.state.step)) checklist.saveStep(step)
        scroll.contentY = 0
    }
    function resumeSetup() {
        if (!manager.state.selected) { showStep("find"); return }
        // Recheck installation after reopening. Never replay an interrupted action.
        const saved = checklist.state.step
        showStep(manager.state.diagnosticReceipt && checklist.state.installed &&
                 ["remote","public","filen","test","finish"].includes(saved) ? saved : "check")
    }
    Connections {
        target: checklist
        function onPaired() {
            if (win.guiding && win.journey === "find") win.showStep("check")
        }
    }
    Connections {
        target: accounts
        function onChanged() {
            if (win.guiding && win.journeyKey && win.journeyKey !== accounts.state.testKey) {
                win.journey = ""
                win.selectedPage = "Home"
            }
        }
    }
    Timer {
        interval: 15000; repeat: true; running: true
        onTriggered: checklist.tick(win.visibility === Window.Minimized, win.selectedPage === "Installation")
    }
    function showWebsiteLinks() {
        if (!manager.state.canCheck || accounts.state.busy || accounts.state.writing || manager.state.identityIssue) return
        linksOnly = true
        showStep("finish")
    }
    function openSelectedFiles() {
        if (manager.state.identityIssue) { win.selectedPage = "Devices"; return }
        win.selectedPage = "Files"
        if (!filesController.state.locked && filesPage.item) {
            filesPage.item.advancedTools = false
            filesPage.item.syncSelection()
            filesController.openUsb(manager.state.selected, filesPage.item.route, filesPage.item.authentication)
        }
    }
    function openAccountSetup(action, backup) {
        if (updateBlocked) { selectedPage = "Updates"; return }
        if (!guiding) selectedPage = "Account setup"
        if (action && manager.state.selected && !accounts.state.busy)
            accounts.start(action === "cloud" ? "guide-check" : action === "sample" ? "guide-sample" : action === "tailscale" ? "guide-private" : action === "public" ? "guide-website" : "guide-filen")
    }
    function openPreparedPiCheck() {
        if (updateBlocked) { selectedPage = "Updates"; return }
        const sd = installationController.state.sd
        if (sd.previousWrite === "prepared-offline" || sd.ejectStatus === "ejected") {
            showStep(checklist.state.sameCard ? "check" : "find")
        } else if (!sd.locked) {
            selectedPage = manager.state.selected ? "Diagnostics" : "Devices"
        }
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
    property bool collapsed: width < 900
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
    onClosing: close => { if (updates.state.installing || manager.state.websiteRestarting || accounts.state.writing) close.accepted = false; else manager.close() }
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
        if (selectedPage === "Terminal" && accountTerminal.item) accountTerminal.item.setupGuide = false
        if (selectedPage !== "Installation") {
            if (manager.state.localStarting) manager.closeLocalSite()
            linksOnly = false
            journey = ""
        }
        scroll.contentY = 0
    }
    palette.window: bg
    palette.windowText: ink
    palette.base: surface
    palette.text: ink
    palette.button: subtle
    palette.buttonText: ink
    palette.highlight: accent
    palette.highlightedText: design.accentText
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
        Copy { text: caption; color: win.muted; font.pixelSize: design.secondarySize; Layout.fillWidth: true }
        Ui.Select {
            theme: design
            id: combo
            Layout.fillWidth: true; implicitHeight: 38
            Accessible.name: parent.caption
            onActivated: parent.chosen(currentText)
        }
    }
    component Field: ColumnLayout {
        property string caption
        property string fieldKey
        property alias input: fieldInput
        spacing: 6
        Layout.fillWidth: true
        Copy { text: caption; color: win.muted; font.pixelSize: design.secondarySize; Layout.fillWidth: true }
        Ui.Input {
            theme: design
            id: fieldInput
            background: Rectangle { radius: 7; color: win.surface; border.color: fieldInput.activeFocus ? win.accent : win.line; border.width: fieldInput.activeFocus ? 2 : 1 }
            objectName: "field_" + parent.fieldKey
            Layout.fillWidth: true; implicitHeight: 40
            Accessible.name: parent.caption
            enabled: !manager.state.busy
            text: manager.state.form[parent.fieldKey]
            selectByMouse: true; maximumLength: 256
            onTextEdited: manager.setField(parent.fieldKey, text)
            onActiveFocusChanged: if (activeFocus) enrollment.reveal(this)
        }
    }
    Rectangle {
        id: sidebar
        anchors.left: parent.left; anchors.top: parent.top; anchors.bottom: parent.bottom
        width: win.collapsed ? 72 : 218
        color: design.sidebar
        ColumnLayout {
            anchors.fill: parent; anchors.margins: 16; spacing: win.height < 720 ? 2 : 6
            RowLayout {
                Layout.topMargin: win.height < 720 ? 0 : 10; Layout.bottomMargin: win.height < 720 ? 12 : 23; spacing: 10
                Rectangle {
                    implicitWidth: 38; implicitHeight: 38; radius: 11; color: "#266add"
                    Icon { anchors.centerIn: parent; kind: "Root disk"; stroke: "#ffffff" }
                }
                ColumnLayout {
                    visible: !win.collapsed; spacing: 2
                    Copy { text: "CloudStick"; color: win.ink; font.pixelSize: 17; font.weight: Font.DemiBold }
                    Copy { text: "Direct Manager"; color: win.muted; font.pixelSize: 15; font.letterSpacing: 0.5 }
                }
            }
            ScrollView {
                id: navigationScroll; Layout.fillWidth: true; Layout.fillHeight: true; clip: true
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                ColumnLayout { width: navigationScroll.availableWidth; spacing: win.height < 720 ? 2 : 6
            Repeater {
                model: ["Home", "Files", "Backup", "Devices", "Installation", "Settings", "Updates", "Overview", "Diagnostics", "Services", "Terminal"]
                delegate: Button {
                    id: nav
                    required property string modelData
                    Layout.fillWidth: true; implicitHeight: win.height < 720 ? 36 : 42
                    visible: ["Updates", "Overview", "Diagnostics", "Services", "Terminal"].indexOf(modelData) < 0 || win.advancedOpen || win.selectedPage === modelData
                    objectName: "nav" + modelData
                    Accessible.name: modelData
                    enabled: !updates.state.installing && !updates.state.recovery
                    onClicked: {
                        win.selectedPage = modelData
                    }
                    ToolTip.visible: hovered && win.collapsed
                    ToolTip.text: modelData
                    background: Rectangle { radius: 8; color: win.selectedPage === nav.modelData ? win.tint : nav.hovered ? win.surface : "transparent"; border.color: nav.activeFocus ? win.accent : "transparent"
                        Rectangle {
                            visible: win.selectedPage === nav.modelData
                            anchors.left: parent.left; anchors.verticalCenter: parent.verticalCenter
                            width: 3; height: 18; radius: 2; color: win.accent
                        }
                    }
                    contentItem: RowLayout {
                        spacing: 12
                        Icon { kind: nav.modelData; stroke: win.selectedPage === nav.modelData ? win.accent : win.muted; Layout.alignment: Qt.AlignHCenter }
                        Copy { visible: !win.collapsed; text: nav.modelData; color: win.ink; font.pixelSize: design.secondarySize; Layout.fillWidth: true }
                    }
                }
            }
            Action {
                objectName: "advancedNavigation"
                Accessible.name: win.advancedOpen ? "Hide advanced tools" : "Advanced tools"
                text: win.collapsed ? "···" : Accessible.name
                ToolTip.visible: hovered && win.collapsed
                ToolTip.text: Accessible.name
                Layout.fillWidth: true
                onClicked: win.advancedOpen = !win.advancedOpen
            }
                }
            }
            Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: win.line }
            Button {
                id: collapseControl
                objectName: "collapseButton"; Layout.fillWidth: true; implicitHeight: 36
                Accessible.name: "Toggle sidebar collapse"
                onClicked: win.collapsed = !win.collapsed
                ToolTip.visible: hovered; ToolTip.text: win.collapsed ? "Expand sidebar" : "Collapse sidebar"
                background: Rectangle { radius: 8; color: collapseControl.hovered ? win.subtle : "transparent"; border.color: collapseControl.activeFocus ? "#77baff" : win.line }
                contentItem: RowLayout {
                    Icon { kind: "collapse"; stroke: win.muted; Layout.alignment: Qt.AlignHCenter }
                    Copy { visible: !win.collapsed; text: "Collapse sidebar"; color: win.muted; font.pixelSize: design.secondarySize; Layout.fillWidth: true }
                }
            }
        }
    }
    Item {
        anchors.left: sidebar.right; anchors.right: parent.right; anchors.top: parent.top; anchors.bottom: parent.bottom
        Rectangle {
            id: header
            enabled: !updates.state.installing && !updates.state.recovery
            width: parent.width; height: 58; color: win.bg
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: win.line }
            RowLayout {
                anchors.fill: parent; anchors.leftMargin: 26; anchors.rightMargin: 26; spacing: 10
                Copy {
                    text: win.selectedPage === "Home" ? "Home" : win.guiding && win.journey === "find" ? "Connect your CloudStick" : manager.state.selectedLabel || "CloudStick Direct Manager"
                    elide: Text.ElideRight
                    font.pixelSize: design.secondarySize
                    color: win.muted
                    Layout.fillWidth: true
                }
                Action { objectName: "reloadButton"; text: "Reload devices"; visible: win.selectedPage === "Devices"; Accessible.name: "Reload local registry"; onClicked: manager.reload() }
                Action { objectName: "themeButton"; text: win.dark ? "Light mode" : "Dark mode"; Accessible.name: "Switch Light Dark theme"; onClicked: manager.setAppearance(win.dark ? "Light" : "Dark") }
            }
        }
        Loader {
            anchors.top: header.bottom; anchors.bottom: parent.bottom
            anchors.left: parent.left; anchors.right: parent.right
            id: accountTerminal
            visible: win.selectedPage === "Terminal"
            active: terminalAvailable && (visible || source.toString() !== "")
            onVisibleChanged: if (visible && terminalAvailable && !item) setSource("Terminal.qml", {shell: win, controller: terminalController, names: Qt.binding(() => manager.state.names)})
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
            id: filesPage
            visible: win.selectedPage === "Files"
            Component.onCompleted: setSource("Files.qml", {shell: win, controller: filesController, selectionBridge: manager, names: Qt.binding(() => manager.state.names)})
        }
        Loader {
            anchors.top: header.bottom; anchors.bottom: parent.bottom
            anchors.left: parent.left; anchors.right: parent.right
            visible: win.selectedPage === "Installation" && !win.guiding
            Component.onCompleted: setSource("Installation.qml", {shell: win, controller: installationController, managerBridge: manager})
        }
        Copy {
            anchors.top: header.bottom; anchors.left: parent.left; anchors.right: parent.right
            anchors.margins: 26
            visible: win.selectedPage === "Terminal" && !terminalAvailable
            text: "The terminal is unavailable because Qt WebEngine is missing."
            wrapMode: Text.Wrap
        }
        Flickable {
            id: scroll
            visible: win.selectedPage !== "Terminal" && win.selectedPage !== "Files" && (win.selectedPage !== "Installation" || win.guiding)
            objectName: "overviewScroll"
            anchors.top: header.bottom; anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right
            contentWidth: width; contentHeight: page.implicitHeight + 48
            clip: true; boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
            ColumnLayout {
                id: page
                x: Math.round((scroll.width - width) / 2); y: 24; width: Math.min(scroll.width - 48, 1140); spacing: design.gap
                SetupJourney {
                    visible: win.guiding
                    Layout.fillWidth: true
                    Layout.maximumWidth: 800
                    shell: win
                    onReturnHome: win.selectedPage = "Home"
                }
                Accounts {
                    guided: win.guiding
                    visible: win.selectedPage === "Account setup" || (win.guiding && ["remote", "public", "filen", "test"].includes(win.journey)
                             && (accounts.state.busy || accounts.state.action === ({remote:"guide-private", public:"guide-website", filen:"guide-filen", test:"guide-sample"})[win.journey]))
                    Layout.fillWidth: true
                    Layout.maximumWidth: 780
                    shell: win
                    controller: accounts
                    bridge: manager
                    onPhaseChanged: if (visible) scroll.contentY = 0
                }
                Rectangle {
                    visible: win.selectedPage === "Services"
                    Layout.fillWidth: true; implicitHeight: notice.implicitHeight + 26; radius: 9
                    color: win.tint
                    border.color: win.line
                    ColumnLayout {
                        id: notice
                        anchors.left: parent.left; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; anchors.margins: 16; spacing: 5
                        Copy { Layout.fillWidth: true; text: manager.state.hasReport ? "LAST-READ SNAPSHOT · NOT LIVE" : "NO CURRENT READING"; font.pixelSize: design.secondarySize; font.weight: Font.Bold; color: win.accent }
                        Copy { Layout.fillWidth: true; text: manager.state.status; color: win.muted; font.pixelSize: design.secondarySize }
                    }
                }
                Ui.PageHeader {
                    visible: !win.guiding && ["Home", "Overview", "Devices", "Backup", "Diagnostics", "Account setup"].indexOf(win.selectedPage) < 0
                    theme: design
                    title: win.selectedPage === "Updates" ? "Software updates" : win.selectedPage
                }
                ColumnLayout {
                    visible: win.selectedPage === "Home"
                    Layout.fillWidth: true
                    spacing: design.gap
                    id: home
                    readonly property var progress: checklist.state
                    readonly property var sd: installationController.state.sd
                    readonly property bool paired: !!manager.state.selected
                    property bool reviewing: false
                    Ui.PageHeader { theme: design; title: home.paired ? manager.state.selectedLabel : "Welcome to CloudStick" }
                    Action {
                        visible: !!manager.state.localAddress
                        text: "Close website link"
                        onClicked: manager.closeLocalSite()
                    }
                    Ui.Card {
                        id: checkCard
                        theme: design
                        visible: home.paired && !manager.state.identityIssue
                        Layout.fillWidth: true
                        implicitHeight: checkContent.implicitHeight + 32
                        readonly property var checks: manager.state.diagnosticRows.filter(row => row.state !== "not-tested")
                        readonly property int passed: checks.filter(row => row.state === "healthy").length
                        readonly property bool blocked: accounts.state.busy || accounts.state.writing || win.updateBlocked || installationController.state.busy
                        ColumnLayout {
                            id: checkContent
                            anchors.fill: parent; anchors.margins: 16; spacing: 10
                            Flow {
                                Layout.fillWidth: true; spacing: 8
                                Action {
                                    objectName: "homeCheck"
                                    text: manager.state.diagnosing ? "Checking…" : "Check my CloudStick"
                                    emphasis: true
                                    enabled: manager.state.canCheck && !checkCard.blocked
                                    onClicked: manager.check("diagnostics")
                                }
                                Action {
                                    objectName: "stopHomeCheck"
                                    visible: manager.state.diagnosing
                                    text: "Cancel check"
                                    onClicked: manager.stopDiagnostics()
                                }
                                Action {
                                    objectName: "homeResults"
                                    visible: checkCard.checks.length > 0
                                    text: "See details"
                                    onClicked: win.selectedPage = "Diagnostics"
                                }
                            }
                            Copy {
                                objectName: "homeCheckMessage"
                                Layout.fillWidth: true
                                text: manager.state.diagnosing ?
                                      (homeConnection.keyed ? "Checking your CloudStick…" : "If a password window opens, use your Pi password. Press Alt+Tab to find the window.") :
                                      manager.state.diagnosticNotice || (checkCard.blocked || manager.state.busy ? "Finish the current task before checking again." :
                                      manager.state.deviceCheck === "Last connection check failed" ? "Couldn’t reach your CloudStick. Check your connection and try again." :
                                      checkCard.checks.length ? "" : "Check the Pi, USB storage, website, private access and backup together.")
                                visible: text.length > 0
                            }
                            Copy {
                                objectName: "homeCheckSummary"
                                Layout.fillWidth: true
                                visible: checkCard.checks.length > 0
                                text: checkCard.passed + " of " + checkCard.checks.length + " checks passed · " + homeConnection.lastSeen(manager.state.diagnosticReceipt)
                            }
                            GridLayout {
                                visible: checkCard.checks.length > 0
                                Layout.fillWidth: true
                                columns: width >= 810 ? 3 : width >= 540 ? 2 : 1
                                columnSpacing: 12; rowSpacing: 6
                                Repeater {
                                    model: checkCard.checks
                                    delegate: Copy {
                                        required property var modelData
                                        Layout.fillWidth: true
                                        readonly property var labels: ({"One-time setup receipt": "Installation", "Website password protection": "Website lock",
                                            "Pi health report": "Pi health", "Protected USB source": "USB storage",
                                            "Tailscale account connection": "Tailscale sign-in", "Automatic backup service": "Backup service"})
                                        text: (labels[modelData.title] || modelData.title) + " · " +
                                              (modelData.state === "healthy" ? "Passed" : modelData.state === "failed" ? "Failed" : "Unknown")
                                        color: modelData.state === "healthy" ? win.ink : design.warning
                                    }
                                }
                            }
                            Copy {
                                Layout.fillWidth: true
                                visible: checkCard.checks.length > 0
                                color: win.muted
                                text: "This checks website protection and the backup service. Website sign-in and file transfers need separate tests."
                            }
                            Copy {
                                Layout.fillWidth: true
                                color: win.muted
                                visible: home.progress.watch || home.progress.paused || (!!home.progress.seen && !checkCard.checks.length)
                                text: (home.progress.paused ? "Automatic checks paused. See More options." : home.progress.watch ? "Automatic connection checks on" : "") +
                                      (home.progress.seen ? "  Last seen " + homeConnection.lastSeen(home.progress.seen) : "")
                            }
                        }
                    }
                    Ui.ActionCard {
                        visible: !home.paired && manager.state.names.length === 0 && !home.sd.locked
                        theme: design; kind: "Installation"; primary: true
                        title: "Set up a new CloudStick"
                        description: "Use a new SD card with Raspberry Pi OS on it."
                        actionText: "Get started"
                        onActivated: win.selectedPage = "Installation"
                    }
                    Ui.ActionCard {
                        visible: !home.paired
                        theme: design; kind: "Devices"; primary: manager.state.names.length > 0 || home.sd.locked
                        title: manager.state.names.length ? "Choose a saved CloudStick" : "Connect to an existing CloudStick"
                        description: "Find your Pi on your Wi-Fi. Use your pairing file to check it is yours."
                        actionText: "Connect"
                        onActivated: { if (manager.state.names.length) win.selectedPage = "Devices"; else win.showStep("find") }
                    }
                    Ui.ActionCard {
                        visible: home.paired
                        objectName: "homeOpenUsb"
                        theme: design; kind: manager.state.identityIssue ? "Devices" : "Files"; primary: true
                        title: manager.state.identityIssue ? "Is this your CloudStick?" : "My USB files"
                        description: manager.state.identityIssue ? "Manager stopped because the Pi’s identity did not match. Check the device before connecting again." :
                            filesController.state.locked ? "Files is connected or connecting to " + filesController.state.device + ". Close that session to switch." : "Find a file and save it on this computer."
                        actionText: manager.state.identityIssue ? "Review device" : "Open files"
                        onActivated: {
                            win.openSelectedFiles()
                        }
                    }
                    Flow {
                        visible: home.paired && !manager.state.identityIssue; Layout.fillWidth: true; spacing: 8
                        Action { text: "Backup status"; onClicked: win.selectedPage = "Backup" }
                        Action { objectName: "homeLinks"; text: "My website links"; enabled: manager.state.canCheck && !manager.state.identityIssue && !accounts.state.busy; onClicked: win.showWebsiteLinks() }
                        Action { objectName: "continueSetup"; text: "Continue setup"; visible: !home.progress.ready || !!home.progress.step; enabled: manager.state.canCheck && !manager.state.identityIssue && !accounts.state.busy; onClicked: win.resumeSetup() }
                    }
                    Copy {
                        Layout.fillWidth: true
                        visible: home.progress.recovery
                        text: "Installation needs review. Keep the card as it is and check recovery before continuing."
                    }
                    Action {
                        visible: home.sd.locked && (!home.paired || home.reviewing || home.sd.ejectStatus !== "ejected" || home.progress.recovery)
                        text: home.sd.ejectStatus === "ejected" ? "Review startup instructions" : "Review previous card preparation"
                        onClicked: win.selectedPage = "Installation"
                    }
                    Copy { Layout.fillWidth: true; visible: home.reviewing && home.progress.ready; text: "Setup checks completed · " + home.progress.checked + ". Check again for current status." }
                    Action { text: home.reviewing ? "Show less" : (home.paired ? "More options" : "See setup steps"); onClicked: home.reviewing = !home.reviewing }
                    ColumnLayout {
                        visible: home.reviewing
                        Layout.fillWidth: true; spacing: 10
                        ConnectionStatus { id: homeConnection; visible: home.paired; compact: true; shell: win; Layout.fillWidth: true }
                        Flow {
                            Layout.fillWidth: true; spacing: 8; visible: home.paired
                            Action { text: "Device details"; onClicked: win.selectedPage = "Overview" }
                            Action { text: "Choose another device"; onClicked: win.selectedPage = "Devices" }
                        }
                        Copy { text: "Setup checklist"; font.pixelSize: design.sectionSize; font.weight: Font.DemiBold }
                        Copy { Layout.fillWidth: true; visible: home.progress.saveFailed; text: "Could not save this checklist. Check storage on this computer." }
                        Copy { Layout.fillWidth: true; visible: home.progress.recovery; color: design.warning; text: "Setup needs recovery. Keep the card as it is. Open diagnostics to check again and save a support report." }
                        Repeater {
                            model: [
                                ["1. Prepare Raspberry Pi OS", home.paired ? "Existing device" : home.sd.inspected || home.sd.phase === "prepared-offline" ? "Card checked" : "Use Raspberry Pi Imager for a new card"],
                                ["2. Prepare CloudStick software", home.progress.installed ? "Installation detected" : home.paired ? "Check on device" : home.sd.phase === "prepared-offline" ? "Card prepared" : home.sd.locked ? "Review saved card record" : "New cards only"],
                                ["3. Safely eject and start", home.paired ? "Existing device" : home.sd.ejectStatus === "ejected" ? "Ejected · start with USB data unplugged" : "Keep power separate from USB data"],
                                ["4. Find and pair", home.paired ? "Saved · " + manager.state.selectedLabel : "Use Devices and trusted media"],
                                ["5. Private remote access", home.progress.remote || "Optional"],
                                ["6. Filen backup", home.progress.backup || "Optional"],
                                ["7. Functional checks", (home.progress.checked || "Run device checks") + (home.progress.sample ? " · USB sample matched" : home.progress.backup === "enabled" ? " · Test USB backup" : "")],
                                ["8. Ready for normal use", home.progress.ready ? "Selected checks passed previously" : "Checks remaining"]]
                            delegate: Copy { required property var modelData; Layout.fillWidth: true; text: modelData[0] + " · " + modelData[1] }
                        }
                        Flow {
                            visible: home.paired; Layout.fillWidth: true; spacing: 8
                            Action { objectName: "setupNext"; emphasis: true; enabled: manager.state.canCheck && !accounts.state.busy
                                text: home.progress.recovery ? "Check recovery status" : !home.progress.installed ? "Check existing installation" : !home.progress.remote ? "Set up private access" : !home.progress.backup ? "Set up cloud backup" : home.progress.backup === "enabled" && !home.progress.sample ? "Test USB backup" : "Run device checks"
                                onClicked: win.resumeSetup()
                            }
                            Action { visible: home.progress.installed && (!home.progress.remote || !home.progress.backup); text: !home.progress.remote ? "Skip private access" : "Skip cloud backup"; onClicked: checklist.skip(!home.progress.remote ? "remote" : "backup") }
                        }
                    }
                }
                Action {
                    visible: win.selectedPage === "Updates" && !!manager.state.localAddress
                    text: "Close website link to allow updates"
                    onClicked: manager.closeLocalSite()
                }
                ProductRelease {
                    visible: win.selectedPage === "Updates"
                    Layout.fillWidth: true
                    Layout.maximumWidth: 960
                    theme: design
                }
                Card {
                    visible: win.selectedPage === "Services"
                    Layout.fillWidth: true; implicitHeight: deviceTools.implicitHeight + 40
                    ColumnLayout { id: deviceTools; anchors.fill: parent; anchors.margins: 20; spacing: 16
                        Choice { caption: "Your CloudStick"; controlName: "servicesDeviceChoice"; Layout.fillWidth: true; model: manager.state.names; currentIndex: model.indexOf(manager.state.selected); onChosen: value => manager.selectDevice(value) }
                        Flow { Layout.fillWidth: true; spacing: 10
                            Action { text: "Read device status"; emphasis: true; enabled: manager.state.canCheck; onClicked: manager.check("monitoring") }
                            Action { text: "Connection settings"; onClicked: win.selectedPage = "Devices" }
                            BusyIndicator { visible: manager.state.busy; running: visible; width: 32; height: 32 }
                            Action { visible: manager.state.canCancel; text: "Cancel check"; onClicked: manager.cancel() }
                        }
                        Copy { Layout.fillWidth: true; text: manager.state.status; color: win.muted }
                        ColumnLayout { visible: win.selectedPage === "Services"; Layout.fillWidth: true; spacing: 12
                            Copy { text: "Service readings"; font.pixelSize: 19; font.weight: Font.DemiBold; Layout.fillWidth: true }
                            Action { objectName: "reviewWebsiteRestart"; text: "Review website restart"; enabled: !!manager.state.websiteApproval
                                onClicked: {
                                    websiteRestart.approval = manager.state.websiteApproval
                                    websiteRestart.device = manager.state.selected
                                    websiteRestart.open()
                                }
                            }
                            Copy { Layout.fillWidth: true; text: manager.state.websiteResult; visible: !!text }
                            Ui.Details {
                                theme: design
                                Layout.fillWidth: true
                                title: "When can I restart the website?"
                                Copy { Layout.fillWidth: true; text: "Read service status with a verified SSH key connection over Local or Tailscale."; color: win.muted }
                            }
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
                ColumnLayout {
                    visible: win.selectedPage === "Settings"
                    Layout.fillWidth: true
                    Layout.maximumWidth: 900
                    spacing: 12
                    Ui.SettingsRow {
                        theme: design
                        kind: "Settings"
                        title: "Appearance"
                        description: "Choose a theme for Manager."
                        Ui.Select {
                            theme: design
                            objectName: "appearanceChoice"
                            Accessible.name: "Appearance"
                            Layout.preferredWidth: 146
                            model: ["Light", "Dark", "Follow system"]
                            currentIndex: model.indexOf(manager.state.appearance)
                            onActivated: manager.setAppearance(currentText)
                        }
                    }
                    Dialogs.FolderDialog {
                        id: downloadChoice
                        title: "Choose the download folder"
                        onAccepted: filesController.chooseDownloads(selectedFolder)
                    }
                    Ui.SettingsRow {
                        theme: design; kind: "Files"; title: "Download folder"
                        description: filesController.state.folderError ? "Could not save your choice. Check application storage." : filesController.state.folderLabel || "Choose a folder on this computer."
                        Action { objectName: "chooseDownloads"; text: "Choose…"; onClicked: { downloadChoice.currentFolder = filesController.state.downloadFolder; downloadChoice.open() } }
                    }
                    Action {
                        text: "Refresh system appearance"
                        visible: manager.state.appearance === "Follow system"
                        onClicked: manager.resolveAppearance()
                    }
                    Copy { Layout.fillWidth: true; text: manager.state.selectedLabel || "Choose a CloudStick to manage device settings."; font.pixelSize: design.sectionSize; font.weight: Font.DemiBold }
                    Action { text: "Choose a CloudStick"; visible: !manager.state.selected; onClicked: win.selectedPage = "Devices" }
                    ColumnLayout {
                        visible: !!manager.state.selected
                        Layout.fillWidth: true; spacing: 12
                        Ui.SettingsRow {
                            theme: design; kind: "Devices"; title: "Name in Manager"; description: "Only changes the name shown on this computer."
                            Action { objectName: "settingsRename"; text: "Rename"; enabled: manager.state.canCheck; onClicked: devicesPage.renameSelected() }
                        }
                        Ui.SettingsRow {
                            theme: design; kind: "Devices"; title: "Network and sign-in"
                            description: "Review local and private connections. Set Wi-Fi in Raspberry Pi Imager on a new card. Remote Wi-Fi changes are unavailable because they could disconnect this CloudStick."
                            Action { text: "Connections"; onClicked: win.selectedPage = "Devices" }
                        }
                        Ui.SettingsRow {
                            theme: design; kind: "Backup"; title: "Filen cloud backup"
                            description: "Review account and folder, turn backup on, pause or resume. The supported schedule is continuous with a five-minute scan interval."
                            Action { objectName: "settingsBackup"; text: "Manage"; onClicked: win.selectedPage = "Backup" }
                        }
                        Copy { Layout.fillWidth: true; text: "Before account or website checks, safely eject the USB drive and disconnect its data cable. Keep separate power connected." }
                        Ui.SettingsRow {
                            theme: design; kind: "Devices"; title: "Private remote access"
                            description: "Connect your own devices through Tailscale."
                            Action { text: "Review"; enabled: manager.state.canCheck && !accounts.state.busy; onClicked: win.openAccountSetup("tailscale") }
                        }
                        Ui.SettingsRow {
                            theme: design; kind: "Overview"; title: "Public website · optional"
                            description: "A password-protected link for any browser. Publication requires separate approval."
                            Action { text: "Review"; enabled: manager.state.canCheck && !accounts.state.busy; onClicked: win.openAccountSetup("public") }
                        }
                    }
                    Ui.SettingsRow {
                        theme: design; kind: "Updates"; title: "Manager updates"; description: "Choose an update channel and download preferences for this computer."
                        Action { text: "Open"; onClicked: win.selectedPage = "Updates" }
                    }
                    Ui.SettingsRow {
                        theme: design; kind: "Diagnostics"; title: "Privacy and support"; description: "Check the current device and preview information before sharing it."
                        Action { text: "Open"; onClicked: win.selectedPage = "Diagnostics" }
                    }
                    Card {
                        Layout.fillWidth: true
                        implicitHeight: about.implicitHeight + 32
                        ColumnLayout {
                            id: about
                            anchors.fill: parent
                            anchors.margins: 16
                            spacing: 8
                            Copy { text: "About CloudStick Direct"; font.pixelSize: design.sectionSize; font.weight: Font.DemiBold }
                            Copy { text: updates.state.installedProductVersion; color: win.muted; Layout.fillWidth: true }
                            Ui.Details {
                                theme: design
                                title: "Technical details"
                                Layout.fillWidth: true
                                Copy { Layout.fillWidth: true; text: updates.state.advanced }
                                Copy { Layout.fillWidth: true; text: updates.state.runtimeStatus; color: win.muted }
                            }
                        }
                    }
                }
                BackupPage { guided: win.guiding; account: accounts; visible: win.selectedPage === "Backup" || (win.guiding && win.journey === "test" && !accounts.state.busy); Layout.fillWidth: true; shell: win; bridge: manager }
                DiagnosticsPage { visible: win.selectedPage === "Diagnostics"; Layout.fillWidth: true; shell: win; bridge: manager; reportDialog: supportReport }
                DevicesPage { id: devicesPage; visible: win.selectedPage === "Devices"; Layout.fillWidth: true; shell: win; bridge: manager }
                OverviewPage { visible: win.selectedPage === "Overview"; Layout.fillWidth: true; shell: win; bridge: manager }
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
    Dialogs.FileDialog {
        id: pairingFile
        title: "Choose a trusted CloudStick pairing file"
        nameFilters: ["Public pairing files (*.pub)"]
        onAccepted: manager.importPairing(selectedFile)
    }
    Dialog {
        id: enrollment
        objectName: "enrollmentDialog"
        parent: Overlay.overlay
        x: (parent.width - width) / 2; y: (parent.height - height) / 2
        width: Math.min(660, win.width - 40); height: Math.min(690, win.height - 40)
        modal: true; closePolicy: Popup.CloseOnEscape
        visible: manager.state.wizard
        title: manager.state.step === 0 ? "Add device" : "Verify your Pi"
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
                    Copy {
                        visible: win.guiding && manager.state.preparedPairing
                        Layout.fillWidth: true
                        text: manager.state.form.host ? "Ready to check " + manager.state.form.host + " against the card you prepared." : "Looking for your new CloudStick on this network."
                    }
                    ColumnLayout {
                        visible: !win.guiding || !manager.state.preparedPairing || manualConnection.expanded
                        Layout.fillWidth: true
                        Field { id: localAddress; caption: "Local address (optional for private access)"; fieldKey: "host" }
                        Field { caption: "Tailscale address (optional)"; fieldKey: "tailscale" }
                        Field { caption: "Device username"; fieldKey: "username" }
                    }
                    Copy {
                        Layout.fillWidth: true
                        text: manager.state.enrollmentAuth === "SSH key"
                              ? "Manager will sign in with your SSH key and save the device once it connects."
                              : "Use the Pi password you chose in Raspberry Pi Imager. Manager will remember the device."
                        color: win.muted
                    }
                    Ui.Details {
                        objectName: "enrollmentDiscovery"
                        expanded: win.guiding && (!manager.state.preparedPairing || !manager.state.form.host)
                        theme: design
                        title: "device discovery"
                        Layout.fillWidth: true
                        Flow {
                            Layout.fillWidth: true
                            spacing: 8
                            Action { visible: manager.state.names.length > 0; text: "Saved addresses"; enabled: !manager.state.busy; onClicked: manager.savedAddresses() }
                            Action { objectName: "discoverButton"; text: "Find on local network"; enabled: !manager.state.busy; onClicked: manager.discover() }
                            Action { objectName: "discoverTailscaleButton"; text: "Find Tailscale devices"; enabled: !manager.state.busy; onClicked: manager.discoverTailscale() }
                            Action { objectName: "cancelDiscovery"; text: "Cancel search"; visible: manager.state.discovering; onClicked: manager.cancelDiscovery() }
                        }
                        Copy { Layout.fillWidth: true; text: "Search may ask all connected local networks for CloudStick services. Results and recent addresses are limited to your main local connection. For private access, sign in to Tailscale on this computer. You can also enter a known address."; color: win.muted; font.pixelSize: design.secondarySize }
                        Ui.Select {
                            theme: design
                            id: candidate
                            objectName: "candidateChoice"
                            visible: count > 0
                            Layout.fillWidth: true
                            model: manager.state.candidates
                            onModelChanged: currentIndex = -1
                            currentIndex: -1
                            displayText: currentIndex < 0 ? "Choose a device address" : currentText
                            Accessible.name: "Unverified device addresses"
                            enabled: !manager.state.busy
                            onActivated: index => {
                                manager.useCandidate(index)
                                if (localAddress.visible) localAddress.input.forceActiveFocus()
                            }
                        }
                    }
                    Ui.Details {
                        id: manualConnection
                        objectName: "enrollmentAdvanced"
                        theme: design
                        title: "advanced connection settings"
                        Layout.fillWidth: true
                        Field { caption: "Device name (optional)"; fieldKey: "name" }
                        Field { caption: "SSH port"; fieldKey: "port" }
                        Choice {
                            caption: "SSH sign-in"
                            controlName: "enrollmentAuthChoice"
                            Layout.fillWidth: true
                            enabled: !manager.state.busy
                            model: manager.state.authChoices
                            currentIndex: model.indexOf(manager.state.enrollmentAuth)
                            onChosen: value => manager.setEnrollmentAuth(value)
                        }
                    }
                }
                ColumnLayout {
                    visible: manager.state.step === 1; Layout.fillWidth: true; spacing: 12
                    Copy {
                        Layout.fillWidth: true
                        text: manager.state.form.tailscale
                              ? "Connecting through Tailscale · " + manager.state.form.tailscale
                              : "Connecting on the local network · " + manager.state.form.host
                        font.pixelSize: design.secondarySize
                        color: win.muted
                    }
                    Copy {
                        Layout.fillWidth: true
                        visible: !manager.state.preparedPairing
                        text: "Use the pairing file from this CloudStick’s own card after first startup, or a public key file supplied in person by your administrator. Never use a file sent by an unverified device."
                    }
                    Action {
                        objectName: "importPairing"
                        visible: !manager.state.preparedPairing
                        text: "Choose pairing file…"
                        emphasis: true
                        enabled: !manager.state.busy
                        onClicked: pairingFile.open()
                    }
                    Copy {
                        Layout.fillWidth: true
                        visible: !manager.state.preparedPairing
                        text: "For a newly prepared card, shut down the CloudStick safely before moving its card. Copy CloudStick-pairing.pub from the boot volume, then return the card and restart the CloudStick. If missing, ask for the public identity file."
                        color: win.muted
                    }
                    Copy {
                        Layout.fillWidth: true
                        text: manager.state.preparedPairing ? "Manager saved the identity from the card you prepared. It will check that this Pi matches before asking for your Pi password." : manager.state.form.expected ? "Identity  " + manager.state.form.expected : "Alternatively, enter an independently supplied fingerprint under Advanced."
                        wrapMode: Text.WrapAnywhere
                    }
                    CheckBox { objectName: "trustAcknowledgment"; Layout.fillWidth: true; enabled: !manager.state.busy; text: manager.state.preparedPairing ? "I am connecting the Pi with the card I just prepared" : "I got this identity from a trusted source"; checked: manager.state.form.acknowledged; onToggled: manager.acknowledge(checked); onActiveFocusChanged: if (activeFocus) enrollment.reveal(this) }
                    Ui.Details {
                        objectName: "enrollmentManualIdentity"
                        visible: !manager.state.preparedPairing
                        theme: design
                        title: "advanced identity options"
                        Layout.fillWidth: true
                        Field { caption: "Independently confirmed SHA256 fingerprint"; fieldKey: "expected" }
                        TextEdit {
                            id: hostKeyCommands
                            objectName: "hostKeyConsoleCommands"
                            Layout.fillWidth: true
                            readOnly: true
                            selectByMouse: true
                            textFormat: TextEdit.PlainText
                            wrapMode: TextEdit.WrapAnywhere
                            color: win.ink
                            font.family: "monospace"
                            font.pixelSize: design.secondarySize
                            text: "ssh-keygen -l -E sha256 -f /etc/ssh/ssh_host_ed25519_key.pub | awk '{print $2}'"
                        }
                        Action {
                            objectName: "copyHostKeyConsoleCommands"
                            property bool copied: false
                            text: copied ? "Command copied" : "Copy fingerprint command"
                            onVisibleChanged: if (!visible) copied = false
                            onClicked: {
                                hostKeyCommands.selectAll()
                                hostKeyCommands.copy()
                                hostKeyCommands.deselect()
                                copied = true
                            }
                            onActiveFocusChanged: if (activeFocus) enrollment.reveal(this)
                        }
                        Field { caption: "Public Ed25519 host key (optional for Connect)"; fieldKey: "public_key" }
                        TextEdit {
                            id: publicKeyCommand
                            Layout.fillWidth: true
                            readOnly: true
                            textFormat: TextEdit.PlainText
                            wrapMode: TextEdit.WrapAnywhere
                            color: win.muted
                            font.family: "monospace"
                            font.pixelSize: design.secondarySize
                            text: "awk '{print $1, $2}' /etc/ssh/ssh_host_ed25519_key.pub"
                        }
                        Action {
                            text: "Copy public key command"
                            onClicked: {
                                publicKeyCommand.selectAll()
                                publicKeyCommand.copy()
                                publicKeyCommand.deselect()
                            }
                        }
                        Copy { Layout.fillWidth: true; text: manager.state.preview; font.pixelSize: design.secondarySize }
                        Action { text: "Preview derived fingerprint"; enabled: !manager.state.busy; onClicked: manager.previewFingerprint() }
                        Action { text: "Save without connecting"; enabled: !manager.state.busy; onClicked: manager.saveEnrollmentOffline() }
                    }
                }
                Item { implicitHeight: 12 }
            }
        }
        footer: ColumnLayout {
            spacing: 8
            RowLayout {
                Layout.fillWidth: true
                visible: feedback.text.length > 0
                BusyIndicator { running: manager.state.enrollmentConnecting || manager.state.discovering; visible: running; implicitWidth: 22; implicitHeight: 22 }
                Copy {
                    id: feedback
                    objectName: "enrollmentFeedback"
                    Layout.fillWidth: true
                    text: manager.state.feedback
                    font.pixelSize: design.secondarySize
                    color: win.accent
                }
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 10
                Action { text: "Back"; enabled: manager.state.step > 0 && !manager.state.busy; onClicked: manager.previousEnrollment() }
                Item { Layout.fillWidth: true }
                Action { objectName: "closeEnrollment"; text: "Close"; onClicked: manager.closeEnrollment() }
                Action {
                    objectName: "advanceEnrollment"
                    text: manager.state.step === 1 ? "Verify and connect" : manager.state.preparedPairing ? "Check this Pi" : "Connect and save"
                    emphasis: true
                    enabled: !manager.state.busy
                    onClicked: {
                        const step = manager.state.step
                        manager.advanceEnrollment()
                        if (manager.state.step !== step)
                            wizardScroll.contentY = 0
                    }
                }
            }
        }
    }
}
