# Choose your website address

Development preview for the Pi and CloudStick Link. Existing dev22 and dev22.1 images do not include this setting.

## Pick a name on the Pi

1. Open **CloudStick Home → Accounts**. Sign in to Tailscale on the Pi if asked.
2. Under **Website name**, choose **Edit name**. Type just the first part, for example **my-files**. Use letters, numbers and hyphens. Start and end with a letter or number, include a letter, and stay within 63 characters.
3. Check the full address under **Address preview**. CloudStick uses lowercase letters and keeps the ending assigned to your Tailscale network.
4. Select **Review name**. You can cancel before confirming.

**If your site is private**, select **Save name**. This changes the Pi’s name in Tailscale. It keeps public sharing off. To publish later, choose **Set up website** and approve the public sign-in page separately.

**If your site is already public**, choose **Change address** only when you're ready to replace the old link. The website will go offline briefly. Keep the Pi powered and connected while CloudStick checks the new address and sign-in page. Allow about ten minutes. After success, update bookmarks and any shortcuts using the old name. Your website login and the display name on the Pi stay the same.

See [Tailscale machine names](https://tailscale.com/docs/concepts/machine-names) and [how Funnel addresses work](https://tailscale.com/docs/features/tailscale-funnel). This feature does not buy a domain or submit the website to a search engine.

## Find the same link on both devices

- **On your Pi**, look for **Last verified website** near the bottom of Home. For an existing site, open **Accounts → Public website** and check it once if the address is missing.
- **On your laptop**, open the paired **CloudStick Link → Overview** and choose **Check now**. Use **Open** or **Copy link**. If the reading goes stale, check again to enable the buttons.
- The address is the last one the Pi verified. The local website service indicator alone cannot tell you whether the address works on the internet. A private site does not get a public link here.

## If the change stops

If the previous address was restored, check that link before you share it. If CloudStick says the address needs review, keep its recovery files, check the Pi’s Tailscale name and public sharing status, and avoid another rename until the result is clear.

## Test scope

The [name change tests](../installer/setup/test_website_name.py) use temporary files and simulated Tailscale responses. They cover cancellation, name conflicts, unexpected routes, partial file writes and restoration. The [Pi setup tests](../device/cloudstick-os/image/card/test_public_website.py) and [Link tests](../device/cloudstick-os/laptop/test_link_app.py) cover the two views, copying and stale readings.

The offline ARM test used development files over the dev22.1 base image. The laptop test used the extracted Link dev20.14 package. A physical rename, real public address, and installation of this change on an existing card still need separate verification.
