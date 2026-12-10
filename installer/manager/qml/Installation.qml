import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    objectName: "installationWorkspace"
    required property var shell
    required property var controller
    required property var managerBridge
    readonly property var view: controller.state
    color: shell.bg
    component Copy: Label {
        textFormat: Text.PlainText; wrapMode: Text.Wrap
        color: root.shell.ink; font.pixelSize: 13
    }
    component Action: Button {
        implicitHeight: 42; font.pixelSize: 12
        contentItem: Text { text: parent.text; textFormat: Text.PlainText; font: parent.font
            color: parent.enabled ? root.shell.ink : root.shell.muted
            horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter }
        background: Rectangle { radius: 7; color: parent.down ? root.shell.tint : root.shell.surface
            border.color: parent.activeFocus ? root.shell.accent : root.shell.line }
    }
    component Input: TextField {
        required property string field
        implicitHeight: 42; Layout.fillWidth: true
        text: root.view.fields[field]; enabled: !root.view.busy
        color: root.shell.ink; placeholderTextColor: root.shell.muted
        selectByMouse: true
        onEditingFinished: root.controller.setField(field, text)
        background: Rectangle { color: root.shell.surface; radius: 7; border.color: root.shell.line }
    }
    component Toggle: CheckBox {
        contentItem: Text { text: parent.text; textFormat: Text.PlainText; color: root.shell.ink
            font.pixelSize: 12; leftPadding: parent.indicator.width + parent.spacing
            verticalAlignment: Text.AlignVCenter; wrapMode: Text.Wrap }
    }
    Flickable {
        id: body; objectName: "installationScroll"
        anchors.fill: parent; clip: true; contentHeight: content.implicitHeight + 40
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
        ColumnLayout {
            id: content; x: 24; y: 20; width: body.width - 48; spacing: 14
            Copy { text: "Install CloudStick Direct"; font.pixelSize: 26; font.bold: true }
            Copy { Layout.fillWidth: true; text: "Prepare one fresh Raspberry Pi Zero 2 W using the existing installer. Your working CloudStick must not be reinstalled."; color: root.shell.muted }
            Copy { text: "1 · Register and check the fresh device"; font.pixelSize: 17; font.bold: true }
            Copy { Layout.fillWidth: true; text: "Use Devices for discovery/manual registration, independent SSH identity verification, explicit connection and compatibility checks. Nothing connects automatically." }
            RowLayout {
                Action { objectName: "installOpenDevices"; text: "Open Devices"; onClicked: root.shell.selectedPage = "Devices" }
                Action { objectName: "installCheckDevice"; text: "Check selected device"; enabled: !root.managerBridge.state.busy && root.managerBridge.state.selection.length === 1; onClicked: root.managerBridge.check("compatibility") }
            }
            Copy { Layout.fillWidth: true; text: root.managerBridge.state.result; color: root.shell.muted; font.pixelSize: 11 }
            Copy { text: "2 · Choose preferences"; font.pixelSize: 17; font.bold: true }
            Copy { text: "Device label · set the actual hostname in Raspberry Pi Imager" }
            Input { objectName: "installDeviceLabel"; field: "device_label" }
            Copy { text: "Virtual USB capacity" }
            ComboBox { objectName: "installCapacity"; Layout.fillWidth: true; implicitHeight: 42; model: ["16 GiB · supported by the accepted installer"]; enabled: false }
            Copy { text: "Shared folder · a single safe folder name" }
            Input { objectName: "installFolder"; field: "shared_folder" }
            Toggle { objectName: "installTailscale"; text: "Configure Tailscale account connection"; checked: root.view.fields.enable_tailscale; enabled: !root.view.busy; onToggled: root.controller.setField("enable_tailscale", checked) }
            Toggle { objectName: "installFilen"; text: "Include native Filen automatic backup"; checked: root.view.fields.enable_filen; enabled: !root.view.busy; onToggled: root.controller.setField("enable_filen", checked) }
            Copy { text: "Filen destination · account authentication stays on the fresh Pi" }
            Input { objectName: "installFilenDestination"; field: "filen_destination"; enabled: root.view.fields.enable_filen && !root.view.busy }
            Copy { text: "Operating environment" }
            ComboBox { objectName: "installOperatingMode"; Layout.fillWidth: true; implicitHeight: 42
                model: ["preserve", "headless", "desktop"]; enabled: !root.view.busy
                currentIndex: model.indexOf(root.view.fields.operating_mode)
                onActivated: root.controller.setField("operating_mode", currentText) }
            Copy { Layout.fillWidth: true; color: root.shell.muted; text: "Website username and two distinct passwords are entered only at the protected fresh-Pi console. This page never stores them. Desktop mode requires an existing desktop; Wi-Fi is set in Imager or the fresh Pi's existing NetworkManager tools." }
            Copy { text: "3 · Authenticate the installation package"; font.pixelSize: 17; font.bold: true }
            Copy { Layout.fillWidth: true; text: "Use a signed release manifest, signature and publisher public key confirmed through an independent trusted channel. A checksum or selecting a key file alone is not publisher authentication." }
            Copy { text: "Debian package file" }
            Input { objectName: "installPackage"; field: "package"; placeholderText: "/path/to/cloudstick-installer.deb" }
            Copy { text: "Release manifest" }
            Input { objectName: "installManifest"; field: "manifest" }
            Copy { text: "Detached release signature" }
            Input { objectName: "installSignature"; field: "signature" }
            Copy { text: "Independently trusted publisher public key" }
            Input { objectName: "installPublisherKey"; field: "public_key" }
            Copy { text: "Expected release version · independently confirmed" }
            Input { objectName: "installExpectedVersion"; field: "expected_version" }
            Copy { text: "Expected release source commit · independently confirmed" }
            Input { objectName: "installExpectedCommit"; field: "expected_commit" }
            Toggle { objectName: "installTrustPublisher"; text: "I independently verified this publisher key and expected release identity"; checked: root.view.trustConfirmed; enabled: !root.view.busy; onToggled: root.controller.acknowledgeTrust(checked) }
            RowLayout {
                Action { objectName: "installVerifyRelease"; text: "Authenticate and stage package"; enabled: root.view.canVerify; onClicked: root.controller.verifyRelease() }
                Action { objectName: "installBuildPlan"; text: "Review installation plan"; enabled: root.view.verified && !root.view.busy; onClicked: root.controller.buildPlan() }
            }
            Copy { objectName: "installStatus"; Layout.fillWidth: true; text: root.view.message; color: root.shell.accent }
            Copy { Layout.fillWidth: true; visible: root.view.verified; text: "Authenticated local artifact: " + root.view.verifiedArtifact; color: root.shell.muted }
            Copy { visible: root.view.busy; text: "Checking local files/configuration. No device installation is running." }
            Copy { text: "4 · Physical-console installation and verification"; font.pixelSize: 17; font.bold: true }
            Copy { Layout.fillWidth: true; text: "The laptop prepares the plan. On the fresh Pi, install the authenticated package, detach the USB data cable and use a physical tty console. Existing root prompts, freshness checks, checkpoints and required postconditions remain mandatory. SSH or a graphical pseudo-terminal cannot replace the physical-console approval." }
            Repeater { model: root.view.recipe.prerequisites || []
                delegate: Copy { required property string modelData; Layout.fillWidth: true; text: "• " + modelData; color: root.shell.muted } }
            Repeater { model: root.view.recipe.stages || []
                delegate: Rectangle {
                    required property var modelData
                    objectName: "installStage_" + modelData.id
                    Layout.fillWidth: true; implicitHeight: stageColumn.implicitHeight + 28
                    color: root.shell.surface; border.color: root.shell.line; radius: 8
                    ColumnLayout { id: stageColumn; anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top; anchors.margins: 14; spacing: 8
                        Copy { Layout.fillWidth: true; text: modelData.title; font.bold: true }
                        Copy { Layout.fillWidth: true; text: modelData.detail || ""; color: root.shell.muted }
                        TextArea { Layout.fillWidth: true; visible: (modelData.argv || []).length > 0; readOnly: true; selectByMouse: true; wrapMode: TextEdit.Wrap
                            text: modelData.command || ""; textFormat: TextEdit.PlainText; color: root.shell.ink
                            background: Rectangle { color: root.shell.subtle; radius: 5 } }
                    }
                }
            }
            Repeater { model: root.view.recipe.warnings || []
                delegate: Copy { required property string modelData; Layout.fillWidth: true; text: modelData; color: root.shell.muted } }
            Action { objectName: "installReadLocalStatus"; text: "Read this computer's installation status"; enabled: !root.view.busy; onClicked: root.controller.readLocalStatus() }
            Copy { objectName: "installLocalStatus"; Layout.fillWidth: true; text: JSON.stringify(root.view.localStatus, null, 2); color: root.shell.muted }
            Copy { Layout.fillWidth: true; text: "A plan, package upload or closed terminal is not a successful installation. Interrupted checkpoints require review, never an automatic retry. Verify the required postconditions on the fresh Pi, then return to Devices/Overview for explicit normal checks."; color: root.shell.muted }
            Action { objectName: "installReturnOverview"; text: "Return to Overview"; onClicked: root.shell.selectedPage = "Overview" }
        }
    }
}
