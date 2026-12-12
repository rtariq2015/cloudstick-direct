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
    spacing: 18

    Timer { interval: 60000; repeat: true; running: root.visible; onTriggered: root.clock = Date.now() }
    onVisibleChanged: if (visible) clock = Date.now()

    component Copy: Ui.Body { theme: root.theme }
    component Action: Ui.Button { theme: root.theme }
    component Icon: Ui.Icon { dark: root.shell.dark }
    component Card: Ui.Card { theme: root.theme }

    function service(label) {
        return readings.services.find(row => row.label === label)
    }
    function serviceText(label, activeText) {
        const row = service(label)
        if (!row || row.state === "unknown") return "Status unavailable"
        return row.state === "active" ? activeText : row.health
    }

    Card {
        Layout.fillWidth: true
        implicitHeight: hero.implicitHeight + 36
        ColumnLayout {
            id: hero
            anchors.fill: parent
            anchors.margins: 18
            spacing: 13
            RowLayout {
                Layout.fillWidth: true
                spacing: 12
                Rectangle {
                    color: root.theme.tint
                    radius: 10
                    implicitWidth: 44
                    implicitHeight: 44
                    Icon { anchors.centerIn: parent; kind: "Devices" }
                }
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 2
                    Copy {
                        text: root.state.selectedLabel || "Choose a CloudStick"
                        font.pixelSize: root.theme.sectionSize
                        font.weight: Font.DemiBold
                        Layout.fillWidth: true
                    }
                    Copy {
                        text: root.state.busy ? "Checking device…" :
                              root.state.deviceCheck || (root.state.selected ? "Connection check pending" : "Add a device in Devices")
                        color: root.theme.muted
                        Layout.fillWidth: true
                    }
                }
            }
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
            Copy {
                Layout.fillWidth: true
                color: root.theme.muted
                text: root.state.hasReport ? (root.stale ? "Older snapshot · " : "Snapshot · ") + root.readings.last_refreshed + " · Run a fresh check for current readings" : "Device readings are unavailable."
            }
            Flow {
                Layout.fillWidth: true
                spacing: 8
                Action {
                    objectName: "refreshStatus"
                    text: "Refresh status"
                    emphasis: true
                    enabled: root.state.canCheck
                    onClicked: root.bridge.check("monitoring")
                }
                Action {
                    visible: !!root.state.configuredWebsite
                    enabled: root.state.canCheck
                    text: "Open website"
                    onClicked: root.bridge.openConfiguredWebsite()
                }
                Action {
                    text: "Run diagnostics"
                    enabled: root.state.canCheck
                    onClicked: {
                        root.shell.selectedPage = "Diagnostics"
                        root.bridge.check("diagnostics")
                    }
                }
                Action {
                    visible: root.state.canCancel
                    text: "Cancel check"
                    onClicked: root.bridge.cancel()
                }
                Action {
                    visible: root.state.identityIssue || !root.state.selected
                    text: root.state.identityIssue ? "Review connection problem" : "Go to Devices"
                    onClicked: root.shell.selectedPage = "Devices"
                }
            }
        }
    }

    GridLayout {
        Layout.fillWidth: true
        columns: root.width < 560 ? 1 : 3
        columnSpacing: 12
        rowSpacing: 10
        Repeater {
            model: [
                {name: "Website", icon: "Overview", state: root.serviceText("CloudStick website", "Service running")},
                {name: "USB storage", icon: "Root disk", state: root.serviceText("USB gadget", "USB service running")},
                {name: "Backup", icon: "Backup", state: root.serviceText("Filen backup service", "Backup service running")}
            ]
            delegate: Card {
                required property var modelData
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                implicitHeight: feature.implicitHeight + 26
                RowLayout {
                    id: feature
                    anchors.fill: parent
                    anchors.margins: 13
                    spacing: 9
                    Icon { kind: modelData.icon }
                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 3
                        Copy { text: modelData.name; font.weight: Font.DemiBold; Layout.fillWidth: true }
                        Copy { text: modelData.state; color: root.theme.muted; Layout.fillWidth: true }
                    }
                }
            }
        }
    }

    Copy { text: "Device readings"; font.pixelSize: root.theme.sectionSize; font.weight: Font.DemiBold }
    GridLayout {
        Layout.fillWidth: true
        columns: root.width < 740 ? 2 : 4
        columnSpacing: 12
        rowSpacing: 12
        Repeater {
            model: [
                {key: "CPU", label: "Processor", value: root.shell.pct(root.readings.cpu_percent)},
                {key: "RAM", label: "Memory", value: root.shell.pct(root.shell.used(root.readings.memory_total_bytes, root.readings.memory_available_bytes))},
                {key: "Temperature", label: "Temperature", value: root.readings.temperature_c == null ? "—" : root.readings.temperature_c.toFixed(1) + " °C"},
                {key: "Root disk", label: "System storage", value: root.shell.pct(root.shell.used(root.readings.root_total_bytes, root.readings.root_available_bytes))}
            ]
            delegate: Card {
                required property var modelData
                property string value: modelData.value
                objectName: "metric_" + modelData.key
                Layout.fillWidth: true
                Layout.preferredWidth: 1
                implicitHeight: metric.implicitHeight + 30
                ColumnLayout {
                    id: metric
                    anchors.fill: parent
                    anchors.margins: 15
                    spacing: 9
                    RowLayout {
                        Layout.fillWidth: true
                        Copy { text: modelData.label; Layout.fillWidth: true; color: root.theme.muted }
                        Icon { kind: modelData.key }
                    }
                    Copy { text: value; font.pixelSize: 26; font.weight: Font.DemiBold; Layout.fillWidth: true }
                }
            }
        }
    }

    Ui.Details {
        theme: root.theme
        objectName: "overviewAdvanced"
        title: "Technical details"
        Layout.fillWidth: true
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
