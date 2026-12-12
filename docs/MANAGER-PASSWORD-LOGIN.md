# Manager sign-in

CloudStick Direct Manager runs on the laptop and uses the existing OpenSSH client. It provides explicit, read-only connection, compatibility and monitoring checks for registered devices.

## Connect to a registered device

1. Open the Manager from the laptop's graphical desktop:

   ```sh
   cd ~/orca/workspaces/cloudstick-direct/unified-installer
   python3 -B installer/manager/dashboard.py
   ```

2. Select the registered device. Choose its local or private Tailscale route. The recorded local address must be reachable from the laptop; a working private route can be selected explicitly when away from home.
3. Choose **Password** or the existing **SSH key** login method.
4. Click **Test connection**, **Check compatibility** or **Refresh status**. Password mode asks for the device account's password in a separate masked prompt when needed.

Opening a page or selecting a device does not connect automatically. Each successful check is a dated observation, not a continuous connection or current-health guarantee.

The login-method selection is shared by Devices and Overview for the current session. It returns to SSH key when the Manager restarts. Each route permits one password prompt with a 60-second limit; automatic routing can try at most two routes after transport failures.

## What the password is for

Use the password for the device's configured SSH username. Password login must already be permitted by that device. The Manager does not enable it, change keys or reconfigure SSH. If the device permits keys only, use **SSH key**.

The Manager does not save the password in the device registry or preferences. OpenSSH receives the ephemeral response directly from its graphical prompt. Passwords are not passed as command-line arguments or environment variables. Cancel the prompt to abandon authentication.

SSH key mode continues to use the laptop's existing SSH setup. Password mode does not require locating or copying the laptop's private SSH key.

## Device identity is separate from your login

The device's public **host key** and **SHA256 fingerprint** identify the server. They are different from your password and your laptop's login key. Existing registered devices retain their verified identity. For a new device, the enrollment wizard still requires independent host identity verification. Unknown or changed host keys are not trusted automatically.

An authentication or identity failure does not automatically switch login methods or try another route. The interface reports failure without displaying raw credential-bearing output.

## Scope and evidence

This feature adds a laptop-side sign-in option to the existing read-only controls. It does not add service mutation, remote installation, a new SSH engine or changes to Filen, the website, USB or Tailscale.

The [implementation and test report](MANAGER-SSH-PASSWORD-LOGIN.json) records the exact tested candidate, synthetic localhost results, independent review and limitations. The working Pi's password-login support has not been live-tested by this update. Earlier actual Pi key-login and monitoring observations remain separately dated in the [live qualification report](MANAGER-LIVE-QUALIFICATION.json).
