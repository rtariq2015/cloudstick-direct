import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import "ui" as Ui

ColumnLayout {
    id: root
    required property var shell
    required property var bridge
    readonly property var theme: shell.designTheme
    readonly property var state: bridge.state
    readonly property var readings: state.data
    property double clock: Date.now()
    readonly property double readingTime: Date.parse(readings.last_refreshed.replace(" UTC", "Z").replace(" ", "T"))
    readonly property bool stale: clock - readingTime > 5 * 60 * 1000
    readonly property var memoryUse: shell.used(readings.memory_total_bytes, readings.memory_available_bytes)
    readonly property var storageUse: shell.used(readings.root_total_bytes, readings.root_available_bytes)
    spacing: theme.gap

    Timer { interval: 60000; repeat: true; running: root.visible; onTriggered: root.clock = Date.now() }
    onVisibleChanged: if (visible) clock = Date.now()

    component Copy: Ui.Body { theme: root.theme }
    component Action: Ui.Button { theme: root.theme }
    component Card: Ui.Card { theme: root.theme }

    function service(label) {
        return readings.services.find(row => row.label === label)
    }
    function serviceText(label, activeText) {
        const row = service(label)
        if (!row || row.state === "unknown") return "Status unavailable"
        return row.state === "active" ? activeText : row.health
    }

    RowLayout {
        Layout.fillWidth: true
        spacing: 8
        Ui.PageHeader { theme: root.theme; title: "Device overview" }
        Action {
            objectName: "refreshStatus"
            text: root.state.busy ? "Checking…" : "Refresh"
            Accessible.name: "Refresh device status"
            enabled: root.state.canCheck
            onClicked: root.bridge.check("monitoring")
        }
    }

    Card {
        Layout.fillWidth: true
        implicitHeight: identity.implicitHeight + 2 * root.theme.cardPadding
        ColumnLayout {
            id: identity
            anchors.fill: parent
            anchors.margins: root.theme.cardPadding
            spacing: 14
            RowLayout {
                Layout.fillWidth: true
                spacing: 12
                Ui.IconBadge { theme: root.theme; kind: "Devices" }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4
                    Copy {
                        text: root.state.selectedLabel || "Choose a CloudStick"
                        font.pixelSize: root.theme.sectionSize
                        font.weight: Font.DemiBold
                        Layout.fillWidth: true
                    }
                    Copy {
                        text: root.state.busy ? "Checking device…" :
                              root.state.deviceCheck || (root.state.selected ?
                              (root.state.hasReport ? "Last check reached the device" : "Connection check pending") :
                              "Add a device in Devices")
                        color: root.state.identityIssue ? root.theme.warning : root.theme.muted
                        font.pixelSize: root.theme.secondarySize
                        Layout.fillWidth: true
                    }
                    Copy {
                        visible: root.state.hasReport
                        text: (root.stale ? "Older reading · " : "Last reading · ") + root.readings.last_refreshed
                        color: root.theme.muted
                        font.pixelSize: root.theme.secondarySize
                        Layout.fillWidth: true
                    }
                }
                Action {
                    visible: root.state.canCancel
                    text: "Cancel"
                    onClicked: root.bridge.cancel()
                }
            }

            GridLayout {
                Layout.fillWidth: true
                columns: root.width < 460 ? 1 : 3
                columnSpacing: 8
                rowSpacing: 8
                Repeater {
                    model: [
                        {name: "Website", icon: "Overview", service: "CloudStick website", running: "Service running", detail: ""},
                        {name: "USB storage", icon: "Root disk", service: "USB gadget", running: "USB service running", detail: ""},
                        {name: "Backup", icon: "Backup", service: "Filen backup service", running: "Service running", detail: "Transfer not verified"}
                    ]
                    delegate: Ui.FeatureStatusTile {
                        required property var modelData
                        theme: root.theme
                        title: modelData.name
                        kind: modelData.icon
                        statusText: root.serviceText(modelData.service, modelData.running)
                        active: root.service(modelData.service)?.state === "active"
                        detail: modelData.detail
                    }
                }
            }
        }
    }

    GridLayout {
        Layout.fillWidth: true
        columns: root.width < 420 ? 1 : 2
        columnSpacing: 12
        rowSpacing: 12
        Repeater {
            model: [
                {key: "CPU", label: "Processor", percent: root.readings.cpu_percent, value: root.shell.pct(root.readings.cpu_percent)},
                {key: "RAM", label: "Memory", percent: root.memoryUse, value: root.shell.pct(root.memoryUse)},
                {key: "Root disk", label: "System storage", percent: root.storageUse, value: root.shell.pct(root.storageUse)},
                {key: "Temperature", label: "Temperature", percent: null, value: root.readings.temperature_c == null ? "—" : root.readings.temperature_c.toFixed(1) + " °C"}
            ]
            delegate: Ui.MetricCard {
                required property var modelData
                theme: root.theme
                objectName: "metric_" + modelData.key
                title: modelData.label
                value: modelData.value
                percent: modelData.percent
                olderReading: root.stale
            }
        }
    }

    Flow {
        Layout.fillWidth: true
        spacing: 8
        Action {
            visible: !!root.state.selected && !root.state.identityIssue
            text: "Website links"
            emphasis: true
            enabled: root.state.canCheck
            onClicked: root.shell.showWebsiteLinks()
        }
        Action {
            objectName: "overviewDiagnostics"
            text: root.state.diagnosticReceipt ? "See check results" : "Run diagnostics"
            emphasis: !root.state.configuredWebsite && !!root.state.selected
            enabled: root.state.canCheck
            onClicked: {
                root.shell.selectedPage = "Diagnostics"
                if (!root.state.diagnosticReceipt) root.bridge.check("diagnostics")
            }
        }
        Action {
            visible: root.state.identityIssue || !root.state.selected
            text: root.state.identityIssue ? "Review connection problem" : "Go to Devices"
            emphasis: true
            onClicked: root.shell.selectedPage = "Devices"
        }
    }

    Ui.Details {
        theme: root.theme
        objectName: "overviewAdvanced"
        title: "Technical details"
        Layout.fillWidth: true
        Ui.LabeledSelect {
            theme: root.theme
            caption: "Device"
            controlName: "deviceChoice"
            Layout.fillWidth: true
            Layout.maximumWidth: 360
            model: root.state.rows.map(row => row.label)
            currentIndex: root.state.names.indexOf(root.state.selected)
            onChosen: index => root.bridge.selectDevice(root.state.names[index])
        }
        GridLayout {
            Layout.fillWidth: true
            columns: root.width < 550 ? 1 : 2
            Ui.LabeledSelect {
                theme: root.theme
                caption: "Connection route"
                controlName: "routeChoice"
                Layout.fillWidth: true
                model: ["automatic", "local", "tailscale"]
                currentIndex: model.indexOf(root.state.mode)
                onChosen: index => root.bridge.setRoute(model[index])
            }
            Ui.LabeledSelect {
                theme: root.theme
                caption: "SSH sign-in"
                controlName: "authChoice"
                Layout.fillWidth: true
                model: root.state.authChoices
                currentIndex: model.indexOf(root.state.authentication)
                onChosen: index => root.bridge.setAuthentication(model[index])
            }
        }
        Copy {
            Layout.fillWidth: true
            text: "Boot target · " + (root.readings.boot_target || "Unavailable") + "\nUptime · " +
                  (root.readings.uptime_seconds == null ? "Unavailable" : root.readings.uptime_seconds + " seconds") +
                  "\nVirtual USB capacity · " + root.readings.virtual_usb
        }
        Repeater {
            model: root.readings.services
            delegate: RowLayout {
                required property var modelData
                readonly property color statusColor: root.state.serviceColors[modelData.tag] || root.theme.muted
                Layout.fillWidth: true
                Rectangle { objectName: "serviceDot_" + modelData.label; implicitWidth: 6; implicitHeight: 6; radius: 3; color: statusColor }
                Copy { text: modelData.label; Layout.fillWidth: true }
                Copy { objectName: "serviceStatus_" + modelData.label; text: modelData.state + " · " + modelData.health; color: statusColor }
            }
        }
    }
}
