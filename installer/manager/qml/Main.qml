import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

ApplicationWindow {
    id: win
    objectName: "managerWindow"
    function openAccountSetup() {
        if (!terminalAvailable || !accountTerminal.item) { selectedPage = "Terminal"; return }
        accountTerminal.item.openSetup(manager.state.selected || "", manager.state.authentication)
        selectedPage = "Terminal"
    }
    visible: true
    width: 1280
    height: 900
    minimumWidth: 720
    minimumHeight: 600
    title: "CloudStick Direct Manager"
    readonly property bool dark: manager.state.theme === "Dark"
    property bool collapsed: width < 980
    property string selectedPage: "Overview"
    readonly property var data: manager.state.data
    readonly property color bg: dark ? "#0e1726" : "#f3f6fb"
    readonly property color surface: dark ? "#162234" : "#ffffff"
    readonly property color subtle: dark ? "#1c2b40" : "#f7f9fc"
    readonly property color line: dark ? "#2c3b50" : "#dfe6ef"
    readonly property color ink: dark ? "#edf3fc" : "#17283f"
    readonly property color muted: dark ? "#a2b2c8" : "#5c6e85"
    readonly property color accent: dark ? "#77baff" : "#2465c7"
    readonly property color tint: dark ? "#213c59" : "#eaf2ff"
    readonly property bool narrow: width - sidebar.width < 800
    onClosing: manager.close()
    onActiveChanged: if (active) manager.resolveAppearance()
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

    component Copy: Text {
        textFormat: Text.PlainText
        color: win.ink
        font.family: "DejaVu Sans"
        font.pixelSize: 13
        wrapMode: Text.WordWrap
    }
    component Icon: Canvas {
        property string kind: "Overview"
        property color stroke: win.muted
        implicitWidth: 22
        implicitHeight: 22
        onKindChanged: requestPaint()
        onStrokeChanged: requestPaint()
        onPaint: {
            var c = getContext("2d"); c.reset(); c.scale(width / 24, height / 24);
            c.strokeStyle = stroke; c.lineWidth = 1.6; c.lineCap = "round"; c.lineJoin = "round";
            function seg(x,y,a,b) { c.moveTo(x,y); c.lineTo(a,b) }
            c.beginPath();
            if (kind === "Overview") {
                c.rect(3,3,7,7); c.rect(14,3,7,7); c.rect(3,14,7,7); c.rect(14,14,7,7);
            } else if (kind === "Devices" || kind === "RAM") {
                c.rect(5,3,14,18); c.rect(8,7,8,5); seg(9,17,15,17);
            } else if (kind === "Terminal") {
                c.moveTo(4,6); c.lineTo(10,12); c.lineTo(4,18); seg(12,18,20,18);
            } else if (kind === "Files" || kind === "Backup") {
                c.moveTo(3,7); c.lineTo(3,20); c.lineTo(21,20); c.lineTo(21,7); c.lineTo(12,7); c.lineTo(9,4); c.lineTo(3,4); c.closePath();
            } else if (kind === "Temperature") {
                c.moveTo(10,14); c.lineTo(10,5); c.bezierCurveTo(10,1,16,1,16,5); c.lineTo(16,14); c.arc(13,17,4.2,-0.8,3.9); seg(13,8,13,17);
            } else if (kind === "CPU" || kind === "Services") {
                c.rect(6,6,12,12); c.rect(9,9,6,6);
                for(var n=8;n<=16;n+=4) { seg(n,2,n,5); seg(n,19,n,22); seg(2,n,5,n); seg(19,n,22,n) }
            } else if (kind === "Root disk") {
                c.rect(3,5,18,14); seg(3,14,21,14); seg(16,17,18,17);
            } else if (kind === "collapse") {
                c.rect(3,4,18,16); seg(9,4,9,20); c.moveTo(16,9); c.lineTo(13,12); c.lineTo(16,15);
            } else if (kind === "theme") {
                c.arc(12,12,5,0,Math.PI*2);
                for(var a=0;a<8;a++) { var t=a*Math.PI/4; seg(12+8*Math.cos(t),12+8*Math.sin(t),12+10*Math.cos(t),12+10*Math.sin(t)) }
            } else if (kind === "Diagnostics" || kind === "history") {
                c.moveTo(3,14); c.lineTo(7,14); c.lineTo(10,6); c.lineTo(14,19); c.lineTo(17,11); c.lineTo(21,11);
            } else if (kind === "Settings") {
                c.arc(12,12,7,0,Math.PI*2); c.moveTo(15,12); c.arc(12,12,3,0,Math.PI*2); seg(12,2,12,5); seg(12,19,12,22); seg(2,12,5,12); seg(19,12,22,12);
            } else {
                c.moveTo(12,3); c.lineTo(12,16); c.moveTo(7,11); c.lineTo(12,16); c.lineTo(17,11); c.moveTo(4,17); c.lineTo(4,21); c.lineTo(20,21); c.lineTo(20,17);
            }
            c.stroke();
        }
    }
    component Action: Button {
        id: control
        property bool emphasis: false
        implicitHeight: 36
        implicitWidth: contentItem.implicitWidth + leftPadding + rightPadding
        leftPadding: 14; rightPadding: 14
        Accessible.name: text
        contentItem: Text {
            textFormat: Text.PlainText
            text: control.text; color: !control.enabled ? win.muted : win.ink
            font.family: "DejaVu Sans"; font.pixelSize: 12; font.weight: Font.Medium
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: 8
            color: control.down ? win.tint : control.hovered ? win.subtle : control.emphasis ? win.tint : win.surface
            border.color: control.activeFocus ? win.accent : win.line
            border.width: control.activeFocus ? 2 : 1
        }
    }
    component Card: Rectangle {
        color: win.surface; radius: 14; border.color: win.line
    }
    component Choice: ColumnLayout {
        property string caption
        property alias model: combo.model
        property alias currentIndex: combo.currentIndex
        property alias controlName: combo.objectName
        signal chosen(string value)
        spacing: 7
        Copy { text: caption; color: win.muted; font.pixelSize: 10; Layout.fillWidth: true }
        ComboBox {
            id: combo
            Layout.fillWidth: true; implicitHeight: 38
            Accessible.name: parent.caption
            onActivated: parent.chosen(currentText)
            font.family: "DejaVu Sans"; font.pixelSize: 12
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
        Copy { text: caption; color: win.muted; font.pixelSize: 11; Layout.fillWidth: true }
        TextField {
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
                Copy { text: label; color: win.muted; font.pixelSize: 12; Layout.fillWidth: true }
                Icon { kind: label; stroke: win.accent; implicitWidth: 20; implicitHeight: 20 }
            }
            Copy { text: value; font.pixelSize: 30; font.weight: Font.DemiBold; font.letterSpacing: -0.8 }
            Rectangle {
                Layout.fillWidth: true; implicitHeight: 3; radius: 2; color: win.line
                Rectangle { width: parent.width * Math.max(0, progress) / 100; height: 3; radius: 2; color: win.accent }
            }
            Copy { text: detail; color: win.muted; font.pixelSize: 10; Layout.fillWidth: true }
        }
    }

    Rectangle {
        id: sidebar
        anchors.left: parent.left; anchors.top: parent.top; anchors.bottom: parent.bottom
        width: win.collapsed ? 76 : 218
        color: "#101e33"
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
                    Copy { text: "CloudStick"; color: "#ffffff"; font.pixelSize: 17; font.weight: Font.DemiBold }
                    Copy { text: "DIRECT MANAGER"; color: "#9bacc4"; font.pixelSize: 8; font.letterSpacing: 1.6 }
                }
            }
            Copy { visible: !win.collapsed && win.height >= 720; text: "WORKSPACE"; color: "#879ab6"; font.pixelSize: 9; font.letterSpacing: 1.6; Layout.leftMargin: 10; Layout.bottomMargin: 8 }
            Repeater {
                model: ["Overview", "Devices", "Installation", "Files", "Terminal", "Services", "Backup", "Updates", "Diagnostics", "Settings"]
                delegate: Button {
                    id: nav
                    required property string modelData
                    Layout.fillWidth: true; implicitHeight: win.height < 720 ? 32 : 42
                    objectName: "nav" + modelData
                    Accessible.name: modelData
                    onClicked: win.selectedPage = modelData
                    ToolTip.visible: hovered && win.collapsed
                    ToolTip.text: modelData
                    background: Rectangle { radius: 8; color: win.selectedPage === nav.modelData ? "#243f63" : nav.hovered ? "#192d48" : "transparent"; border.color: nav.activeFocus ? "#77baff" : "transparent" }
                    contentItem: RowLayout {
                        spacing: 12
                        Icon { kind: nav.modelData; stroke: win.selectedPage === nav.modelData ? "#90caff" : "#9eafc8"; Layout.alignment: Qt.AlignHCenter }
                        Copy { visible: !win.collapsed; text: nav.modelData; color: win.selectedPage === nav.modelData ? "#ffffff" : "#b7c5d9"; font.pixelSize: 12; Layout.fillWidth: true }
                    }
                }
            }
            Item { Layout.fillHeight: true }
            Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: "#2a3a51" }
            Copy { visible: !win.collapsed; text: win.height < 720 ? "MONITORING + TERMINAL" : "MONITORING + TERMINAL\nExplicit actions · no auto connection"; color: "#9eafc8"; font.pixelSize: 10; lineHeight: 1.6; Layout.topMargin: win.height < 720 ? 0 : 10; Layout.bottomMargin: win.height < 720 ? 0 : 8 }
            Button {
                id: collapseControl
                objectName: "collapseButton"; Layout.fillWidth: true; implicitHeight: 36
                Accessible.name: "Toggle sidebar collapse"
                onClicked: win.collapsed = !win.collapsed
                ToolTip.visible: hovered; ToolTip.text: win.collapsed ? "Expand sidebar" : "Collapse sidebar"
                background: Rectangle { radius: 8; color: collapseControl.hovered ? "#243f63" : "transparent"; border.color: collapseControl.activeFocus ? "#77baff" : "#2a3a51" }
                contentItem: RowLayout {
                    Icon { kind: "collapse"; stroke: "#b7c5d9"; Layout.alignment: Qt.AlignHCenter }
                    Copy { visible: !win.collapsed; text: "Collapse sidebar"; color: "#b7c5d9"; font.pixelSize: 11; Layout.fillWidth: true }
                }
            }
        }
    }
    Item {
        anchors.left: sidebar.right; anchors.right: parent.right; anchors.top: parent.top; anchors.bottom: parent.bottom
        Rectangle {
            id: header
            width: parent.width; height: 80; color: win.surface
            Rectangle { anchors.bottom: parent.bottom; width: parent.width; height: 1; color: win.line }
            RowLayout {
                anchors.fill: parent; anchors.leftMargin: 26; anchors.rightMargin: 26; spacing: 10
                ColumnLayout {
                    Layout.fillWidth: true; spacing: 4
                    Copy { text: "MANAGER / " + win.selectedPage.toUpperCase(); font.pixelSize: 9; font.letterSpacing: 1.4; color: win.muted }
                    Copy { text: "Your workspace, at a glance"; font.pixelSize: win.narrow ? 15 : 18; font.weight: Font.DemiBold }
                }
                Action { objectName: "reloadButton"; text: "Reload"; Accessible.name: "Reload local registry"; onClicked: manager.reload() }
                Action { objectName: "themeButton"; text: win.dark ? "Light" : "Dark"; Accessible.name: "Switch Light Dark theme"; onClicked: manager.setAppearance(win.dark ? "Light" : "Dark") }
            }
        }
        Loader {
            anchors.top: header.bottom; anchors.bottom: parent.bottom
            anchors.left: parent.left; anchors.right: parent.right
            id: accountTerminal
            visible: win.selectedPage === "Terminal"
            active: terminalAvailable
            Component.onCompleted: if (terminalAvailable) setSource("Terminal.qml", {shell: win, controller: terminalController, names: Qt.binding(() => manager.state.names)})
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
            visible: win.selectedPage === "Terminal" && !terminalAvailable
            text: "Optional terminal renderer unavailable. Restart with the approved Qt WebEngine runtime; Overview and Devices remain available."
        }
        Flickable {
            id: scroll
            visible: win.selectedPage !== "Terminal" && win.selectedPage !== "Files" && win.selectedPage !== "Installation"
            objectName: "overviewScroll"
            anchors.top: header.bottom; anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.right: parent.right
            contentWidth: width; contentHeight: page.implicitHeight + 48
            clip: true; boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
            ColumnLayout {
                id: page
                x: 26; y: 24; width: scroll.width - 52; spacing: 20
                Rectangle {
                    Layout.fillWidth: true; implicitHeight: notice.implicitHeight + 26; radius: 9
                    color: win.tint
                    border.color: win.line
                    ColumnLayout {
                        id: notice
                        anchors.left: parent.left; anchors.right: parent.right; anchors.verticalCenter: parent.verticalCenter; anchors.margins: 16; spacing: 5
                        Copy { Layout.fillWidth: true; text: manager.state.hasReport ? "LAST-READ SNAPSHOT · NOT LIVE" : "NO CURRENT READING"; font.pixelSize: 11; font.weight: Font.Bold; color: win.accent }
                        Copy { Layout.fillWidth: true; text: manager.state.status; color: win.muted; font.pixelSize: 11 }
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    ColumnLayout {
                        Layout.fillWidth: true; spacing: 5
                        Copy { text: win.selectedPage; font.pixelSize: 28; font.weight: Font.DemiBold; font.letterSpacing: -0.7 }
                        Copy { text: win.selectedPage === "Overview" ? "A clear view of your device and managed units." : win.selectedPage === "Devices" ? "Manage independently verified identities and explicit read-only checks." : win.selectedPage === "Settings" ? "Appearance preferences for this laptop." : "This section is not supported yet."; color: win.muted; font.pixelSize: 12; Layout.fillWidth: true }
                    }
                    Copy { text: manager.state.busy ? "CHECKING" : "NOT LIVE"; color: win.muted; font.pixelSize: 9; font.letterSpacing: 1.2 }
                }
                Card {
                    visible: ["Overview", "Devices", "Settings"].indexOf(win.selectedPage) < 0
                    Layout.fillWidth: true; implicitHeight: unsupported.implicitHeight + 48
                    ColumnLayout { id: unsupported; anchors.fill: parent; anchors.margins: 24
                        Copy { text: "Not supported yet"; font.pixelSize: 17 }
                        Copy { Layout.fillWidth: true; text: "No installation, file transfer, terminal, service changes, backup or update action is available here."; color: win.muted }
                        Action { text: "Unavailable"; enabled: false }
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
                        Copy { Layout.fillWidth: true; text: "Ctrl / Shift selects several devices. Checks require exactly one selection."; color: win.muted; font.pixelSize: 11 }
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
                                    Copy { text: deviceRow.modelData.receipt; Layout.fillWidth: true; color: win.muted; font.pixelSize: 11 }
                                }
                                onClicked: manager.selectRow(modelData.name, (deviceRow.modifiers & Qt.ControlModifier) !== 0, (deviceRow.modifiers & Qt.ShiftModifier) !== 0)
                                // Mouse and keyboard modifiers are captured without handling the click twice.
                                property int modifiers: 0
                                TapHandler { acceptedButtons: Qt.LeftButton; onPressedChanged: if (pressed) deviceRow.modifiers = point.modifiers }
                                Keys.onPressed: event => { deviceRow.modifiers = event.modifiers }
                            }
                        }
                        Copy { Layout.fillWidth: true; text: manager.state.details; font.pixelSize: 12 }
                        GridLayout { Layout.fillWidth: true; columns: win.narrow ? 1 : 2
                            Choice { Layout.fillWidth: true; caption: "Connection route"; model: ["automatic", "local", "tailscale"]; currentIndex: model.indexOf(manager.state.mode); onChosen: value => manager.setRoute(value) }
                            Choice { Layout.fillWidth: true; caption: "SSH sign-in · session only"; model: manager.state.authChoices; currentIndex: model.indexOf(manager.state.authentication); onChosen: value => manager.setAuthentication(value) }
                        }
                        Copy { Layout.fillWidth: true; text: "Password is asked only for an explicit check by the existing masked helper and never saved. One prompt per route (at most two); up to 60 extra seconds per route. No keys are configured or unlocked."; color: win.muted; font.pixelSize: 11 }
                        Flow { Layout.fillWidth: true; spacing: 8
                            Action { objectName: "testConnection"; text: "Test connection"; enabled: manager.state.canCheck; onClicked: manager.check("connection") }
                            Action { objectName: "testCompatibility"; text: "Check compatibility"; enabled: manager.state.canCheck; onClicked: manager.check("compatibility") }
                            Action { text: "Read status"; enabled: manager.state.canCheck; onClicked: manager.check("monitoring") }
                            Action { text: "View Overview"; onClicked: win.selectedPage = "Overview" }
                            Action { text: "Cancel check"; visible: manager.state.busy; onClicked: manager.cancel() }
                        }
                        Copy { text: "Optional private Tailscale address"; font.pixelSize: 11; color: win.muted }
                        TextField { id: privateAddress; objectName: "privateAddress"; Layout.fillWidth: true; text: manager.state.privateAddress; enabled: manager.state.canCheck; maximumLength: 256; Accessible.name: "Optional private Tailscale address" }
                        Action { objectName: "savePrivateAddress"; text: "Save private address"; enabled: manager.state.canCheck; onClicked: manager.savePrivateAddress(privateAddress.text) }
                        Copy { Layout.fillWidth: true; text: "Saving an address does not connect or configure Tailscale. Saved addresses remain unverified until an explicit test."; color: win.muted; font.pixelSize: 11 }
                        Copy { objectName: "deviceResult"; Layout.fillWidth: true; text: manager.state.result; font.pixelSize: 12 }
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
                            Copy { Layout.columnSpan: win.narrow ? 1 : 2; Layout.fillWidth: true; text: "Explicit read-only checks · no automatic connection · password uses the existing masked helper"; color: win.muted; font.pixelSize: 10 }
                            Action { visible: manager.state.busy; text: "Cancel check"; onClicked: manager.cancel() }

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
                                RowLayout { Layout.fillWidth: true; Copy { text: "Service health"; font.pixelSize: 16; font.weight: Font.DemiBold; Layout.fillWidth: true } Copy { text: manager.state.hasReport ? "LAST-READ" : "UNKNOWN"; color: win.accent; font.pixelSize: 9; font.weight: Font.Bold } }
                                Copy { Layout.fillWidth: true; text: "Managed units · state labels only"; color: win.muted; font.pixelSize: 11 }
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
                                            Copy { text: modelData.label; font.pixelSize: 12; Layout.fillWidth: true }
                                            Copy { objectName: "serviceStatus_" + modelData.label; text: modelData.state + " · " + modelData.health; font.pixelSize: 10; color: statusColor }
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
                                        Copy { text: modelData.label; color: win.muted; font.pixelSize: 10 }
                                        Copy { text: modelData.value; Layout.fillWidth: true; font.pixelSize: 12; font.weight: Font.Medium }
                                    }
                                }
                                Rectangle { Layout.fillWidth: true; implicitHeight: 1; color: win.line }
                                Copy { Layout.fillWidth: true; text: "Root disk reports the operating-system filesystem. It is separate from virtual USB storage."; color: win.muted; font.pixelSize: 11; lineHeight: 1.4 }
                            }
                        }
                    }
                    Card {
                        Layout.fillWidth: true; implicitHeight: history.implicitHeight + 40
                        ColumnLayout {
                            id: history
                            anchors.fill: parent; anchors.margins: 20; spacing: 16
                            RowLayout { Layout.fillWidth: true; Copy { text: "Performance history"; font.pixelSize: 16; font.weight: Font.DemiBold; Layout.fillWidth: true } Copy { text: "NO STORED HISTORY"; color: win.muted; font.pixelSize: 9 } }
                            RowLayout {
                                Layout.fillWidth: true; spacing: 18
                                Rectangle { implicitWidth: 52; implicitHeight: 52; radius: 13; color: win.tint; Icon { anchors.centerIn: parent; kind: "history"; stroke: win.accent; width: 28; height: 28 } }
                                ColumnLayout {
                                    Layout.fillWidth: true; spacing: 6
                                    Copy { text: "A snapshot, without a timeline"; font.pixelSize: 14; font.weight: Font.Medium; Layout.fillWidth: true }
                                    Copy { text: "The current backend has no performance history. No chart or past readings are generated."; color: win.muted; font.pixelSize: 11; lineHeight: 1.4; Layout.fillWidth: true }
                                }
                            }
                        }
                    }
                    Copy { Layout.fillWidth: true; text: "READ-ONLY MANAGER   ·   Snapshot receipt time is not measurement time"; color: win.muted; font.pixelSize: 9; horizontalAlignment: Text.AlignHCenter }
                }
            }
        }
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
                    Copy { Layout.fillWidth: true; text: "Registration is offline. Enter an address and SSH account. Choose sign-in on Overview or Devices before an explicit check."; font.pixelSize: 12 }
                    Action { objectName: "discoverButton"; text: "Find local SSH services"; enabled: !manager.state.busy; onClicked: manager.discover() }
                    Copy { Layout.fillWidth: true; text: "Discovery candidates are untrusted SSH services, not confirmed Raspberry Pis. Manual entry is always available."; color: win.muted; font.pixelSize: 11 }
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
                    Copy { Layout.fillWidth: true; text: "Obtain the PUBLIC Ed25519 host key and SHA256 fingerprint from an independent trusted console or administrator. Never paste a private key or password. No keyscan or connection occurs here."; font.pixelSize: 12 }
                    Field { caption: "Ed25519 public host key (ssh-ed25519 …)"; fieldKey: "public_key" }
                    Field { caption: "Independently confirmed SHA256 fingerprint"; fieldKey: "expected" }
                    Copy { Layout.fillWidth: true; text: manager.state.preview; font.pixelSize: 11 }
                    Action { text: "Preview derived fingerprint"; onClicked: manager.previewFingerprint() }
                    CheckBox { objectName: "trustAcknowledgment"; Layout.fillWidth: true; text: "I checked the fingerprint independently"; checked: manager.state.form.acknowledged; onToggled: manager.acknowledge(checked); onActiveFocusChanged: if (activeFocus) enrollment.reveal(this) }
                    Copy { Layout.fillWidth: true; text: "The derived preview is not independent evidence and never fills the expected fingerprint."; color: win.muted; font.pixelSize: 11 }
                }
                ColumnLayout {
                    visible: manager.state.step === 2; Layout.fillWidth: true; spacing: 14
                    Copy { Layout.fillWidth: true; text: manager.state.review; font.pixelSize: 12 }
                    Copy { Layout.fillWidth: true; text: "Save registers this identity locally. It does not connect, test or authorize installation. The optional private address is saved separately; a failure there leaves the device registered and the private address unsaved."; font.pixelSize: 12; color: win.muted }
                }
                Copy { Layout.fillWidth: true; text: manager.state.feedback; font.pixelSize: 12; color: win.accent }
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
