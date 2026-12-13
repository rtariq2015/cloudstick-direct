import QtQuick
import QtQuick.Layouts
import "ui" as Ui

ColumnLayout {
    id: root
    required property var shell
    property bool compact: false
    readonly property var progress: checklist.state
    readonly property var device: manager.state
    readonly property bool keyed: device.authentication === "SSH key"
    function lastSeen(stamp) {
        const time = new Date(stamp.replace(" ", "T").replace(" UTC", "Z"))
        if (isNaN(time.getTime())) return stamp
        return Qt.formatDateTime(time, "MMM d, h:mm AP")
    }
    spacing: 8
    Ui.Body {
        theme: root.shell.designTheme
        objectName: "connectionReading"
        Layout.fillWidth: true
        text: (root.device.identityIssue ? "Check device identity" :
               root.device.busy ? "Checking…" :
               root.progress.recent ? "Connected" :
               root.progress.seen ? "Last seen" : "Connection not checked") +
               (root.progress.seen ? " · " + root.lastSeen(root.progress.seen) : "")
    }
    Ui.Body {
        theme: root.shell.designTheme
        Layout.fillWidth: true
        color: root.shell.muted
        text: root.progress.paused ? "Checks paused. Check the connection to continue." :
              !root.keyed ? "You use a Pi password. A saved key can help you skip typing it." :
              root.progress.watch ? "Manager checks while it is open. Your Pi handles backups on its own." :
              "Want Manager to keep checking while it is open?"
    }
    Ui.Body {
        theme: root.shell.designTheme
        Layout.fillWidth: true
        text: root.device.status
        visible: root.device.status.indexOf("sign-in key") >= 0
    }
    Flow {
        Layout.fillWidth: true
        spacing: 8
        Ui.Button {
            theme: root.shell.designTheme
            visible: !root.compact || root.progress.paused
            text: "Check connection"
            enabled: root.device.canCheck && !accounts.state.busy
            onClicked: manager.check("connection")
        }
        Ui.Button {
            objectName: "trySavedKey"
            theme: root.shell.designTheme
            visible: !root.keyed
            enabled: root.device.canCheck && !root.device.identityIssue && !accounts.state.busy
            text: "Try a saved key"
            onClicked: manager.trySavedKey()
        }
        Ui.Button {
            theme: root.shell.designTheme
            visible: root.keyed && root.progress.paused && !root.device.identityIssue
            text: "Use Pi password"
            enabled: root.device.canCheck && !accounts.state.busy
            onClicked: { checklist.watch(false); manager.setAuthentication("Password (ask when connecting)") }
        }
        Ui.Button {
            objectName: "watchConnection"
            theme: root.shell.designTheme
            visible: root.keyed || root.progress.watch
            enabled: root.progress.watch || (!root.device.identityIssue && !root.progress.paused && root.device.canCheck)
            text: root.progress.watch ? "Stop automatic checks" : "Check automatically"
            onClicked: checklist.watch(!root.progress.watch)
        }
    }
}
