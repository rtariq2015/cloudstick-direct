"""Selected-card input staging for one-use native Pi provisioning.

The installed laptop helper admits an immutable candidate3 package independently
of a protected bootstrap inventory. No target program, archive parser, product
installation, OS-account edit or image formatter is used by offline preparation.
Retired archive routines below are historical, unreachable from this workflow.
"""
import contextlib
import fcntl
import hashlib
import io
import json
import lzma
import os
import re
import runpy
import secrets
import stat
import subprocess
import sys
import tarfile
import zlib
from pathlib import Path

REQUIRED_PACKAGES = ("ca-certificates", "curl", "dosfstools", "gpg", "kmod", "mount",
                     "mtools", "network-manager", "openssh-client", "passwd", "procps",
                     "python3", "python3-requests", "rsync", "systemd", "tailscale",
                     "util-linux", "zstd")
from sd_target import (SDRejected, Tree, canonical, collect_metadata, digest,
                       open_target, require, targets, validate_target)

BASE = Path(__file__).resolve().parents[1]
APP = Path("/usr/lib/cloudstick-installer")
STATE = "var/lib/cloudstick-sd-install"
CAPACITY = 16 * 1024**3
RESERVE = 10 * 1024**3 + 256 * 1024**2
BOOTSTRAP = "usr/lib/cloudstick-sd-bootstrap"
BOOTSTRAP_FILES = ("sd_firstboot.py", "sd_install.py", "sd_target.py", "sd_provision.py", "sd_network.py")
PACKAGE_PATH = STATE + "/candidate3.deb"
PACKAGE_SHA = "cc2dd652efc6b19125027bbf8ffcb8e83d1b188ddcf0d3359d419988c228e791"
PACKAGE_SIZE = 348340
UNIT_PATH = "etc/systemd/system/cloudstick-sd-finalize.service"
FIRSTBOOT_STATUS = "var/lib/cs-direct-firstboot-status"
LINK_PATH = "etc/systemd/system/multi-user.target.wants/cloudstick-sd-finalize.service"
LINK_TARGET = "../cloudstick-sd-finalize.service"
PENDING = ["Native Pi package/dependency readiness",
           "Native maintenance account and application configuration creation",
           "Native NEW USB image creation and verified local commissioning",
           "Separately approved Filen/Tailscale account sign-in and cloud activation",
           "Physical USB qualification"]
ACCOUNT_FILES = ("passwd", "group", "shadow", "gshadow")
APT_SOURCES = {
    "etc/apt/sources.list.d/debian.sources":
        ({"http://deb.debian.org/debian", "https://deb.debian.org/debian",
          "http://deb.debian.org/debian-security", "https://deb.debian.org/debian-security",
          "http://security.debian.org/debian-security", "https://security.debian.org/debian-security"},
         "/usr/share/keyrings/debian-archive-keyring.gpg"),
    "etc/apt/sources.list.d/raspi.sources":
        ({"http://archive.raspberrypi.com/debian", "https://archive.raspberrypi.com/debian"},
         "/usr/share/keyrings/raspberrypi-archive-keyring.gpg"),
}
PLAN_KEYS = {"schema", "target", "settings", "release", "product_digest", "snapshot",
             "credential_hashes", "first_boot_completion", "writes", "digest"}
IDENTITY_KEYS = {"schema", "product", "version", "architecture", "source_commit"}
ARCHIVE_CAP = 32 * 1024**2
TAR_CAP = 64 * 1024**2
MEMBER_CAP = 16 * 1024**2
ENTRY_CAP = 4096

# Accepted v0.6.0+candidate3, source 2db303a2be9d0921957c6d18ecc0018151c66830.
# Release/package evidence: SHA256 cc2dd652efc6b19125027bbf8ffcb8e83d1b188ddcf0d3359d419988c228e791.
# Fixed source authority; observations and request inventories cannot extend this.
CANDIDATE3_FILES = {'usr/bin/cloudstick-manager': {'mode': 493,
                                'sha256': '7d61bef787518f15f507bd3a96843d2f5c80a0e42064277fd5fd6a48e7b6ffb0'},
 'usr/bin/cloudstick-setup': {'mode': 493,
                              'sha256': 'fc911b9a74f8e044043d21352a126b635e254503ebc892902bfab9564c88dca6'},
 'usr/lib/cloudstick-installer/agent/admitted_worker.py': {'mode': 420,
                                                           'sha256': 'cb91c5dcfade44eeb8128b1a254c238ec4262010bd734e060c73ea545fbafb8c'},
 'usr/lib/cloudstick-installer/agent/background_worker.py': {'mode': 420,
                                                             'sha256': '819e4ee7daf7d32fbb29d2db56e766f298ca5d793ddc3b077c33cfb36665ac4a'},
 'usr/lib/cloudstick-installer/agent/continuation.py': {'mode': 420,
                                                        'sha256': '46e07c490ee15d68e4de60359a72defd20da4f739e64ad696f809e7beb1eeeb3'},
 'usr/lib/cloudstick-installer/agent/coordinator.py': {'mode': 420,
                                                       'sha256': 'c1227e65cc5eaf0b25801889ca63dfd67f147a37d5c25c04f43653420ac82a00'},
 'usr/lib/cloudstick-installer/agent/device_trust.py': {'mode': 420,
                                                        'sha256': 'f60640c86d54a7e126cc177431e9badd7de15b3efa312faae8b13c8cf3febf7c'},
 'usr/lib/cloudstick-installer/agent/diagnostics.py': {'mode': 420,
                                                       'sha256': 'df510bcfae87e39e70a2400ff5540c8960051eb4cac1d6951516973de85c3a57'},
 'usr/lib/cloudstick-installer/agent/github_release.py': {'mode': 420,
                                                          'sha256': 'b7d132bb8a5c44730b96418c3615529ead4f03d47e88732d6cd81836c033183d'},
 'usr/lib/cloudstick-installer/agent/install_approval.py': {'mode': 420,
                                                            'sha256': '5956c1cf66b7f1cb7fc0bb9cd61006ac326b7a14502b99dc1b71a180eea25368'},
 'usr/lib/cloudstick-installer/agent/install_handoff.py': {'mode': 420,
                                                           'sha256': '7dde663ae1c3169d74693c5eb1cbf25f2a9b039cbbc65f3182c890ae2f587f49'},
 'usr/lib/cloudstick-installer/agent/installation_plan.py': {'mode': 420,
                                                             'sha256': '1b2a3ed138329de31291f0ecf39bcd69ca249043d42725d6a16d4ce36700292f'},
 'usr/lib/cloudstick-installer/agent/installer_preflight.py': {'mode': 420,
                                                               'sha256': '596fdc13eacf8d3bd23c3f0026b5dc8fa80324d35192f3de2160b8b27c054644'},
 'usr/lib/cloudstick-installer/agent/job_admission.py': {'mode': 420,
                                                         'sha256': '4b0fd5376971741c1318ab2f0044c4bd4450874c46b24a85d409b686f7e17c7b'},
 'usr/lib/cloudstick-installer/agent/operating_mode.py': {'mode': 420,
                                                          'sha256': 'c81dcd08731b42f42437f171375e1c2fd3b784d35e2f2bd0e61922b4e59b877d'},
 'usr/lib/cloudstick-installer/agent/operation_store.py': {'mode': 420,
                                                           'sha256': 'cf2b2d2dfc9c66f10bb8d2470267f5bbc443c53cb66e35e5c8b74cb0b9795b47'},
 'usr/lib/cloudstick-installer/agent/original_sequence.py': {'mode': 420,
                                                             'sha256': 'bd447bb748f061749c84c7681321622bc9a7de8454fd99abeb1b941d3bd27c89'},
 'usr/lib/cloudstick-installer/agent/package_integrity.py': {'mode': 420,
                                                             'sha256': 'd1ca140774fc3d80f03a2783b3874b32a1ed4e719691002af75fe77297978df0'},
 'usr/lib/cloudstick-installer/agent/package_staging.py': {'mode': 420,
                                                           'sha256': '2ad1957f3a39f8820715289f499a0183d8e0e9d74836ada05b4e4701f3d32cbc'},
 'usr/lib/cloudstick-installer/agent/recovery_engine.py': {'mode': 420,
                                                           'sha256': 'bef9e514bde62b897f4645168b0fb1269ede17a70b286906950ab6604b6d19ff'},
 'usr/lib/cloudstick-installer/agent/release_auth.py': {'mode': 420,
                                                        'sha256': '0c76dd08d68c504d5bfd223735fa4cefe58d2d1593241a215e58cf0fd519c33d'},
 'usr/lib/cloudstick-installer/agent/release_checksum.py': {'mode': 420,
                                                            'sha256': 'beb1f70998cda94727ce9fc2482b43e7cf6147caea39e5dd05b171ace3d4aa13'},
 'usr/lib/cloudstick-installer/agent/release_history.py': {'mode': 420,
                                                           'sha256': '1cdf86901b4246653c89477c647491dab8eefc6e085b2761f04bf1a4eda320b1'},
 'usr/lib/cloudstick-installer/agent/systemd_worker.py': {'mode': 420,
                                                          'sha256': '883ee5d5d42c7e1f321df24e8bce8f0c9f25a146cd40571463324fe80c900037'},
 'usr/lib/cloudstick-installer/agent/trusted_request.py': {'mode': 420,
                                                           'sha256': '6de4cbf653e3eed5fb0c73d2c4820a4097fffedefde23f4ef5961a7bc4f812db'},
 'usr/lib/cloudstick-installer/install.py': {'mode': 420,
                                             'sha256': '7d73b3c45156ea0092f574afef62cd8742f11c9e8f19527e32df6ee1850498e9'},
 'usr/lib/cloudstick-installer/manager/appearance.py': {'mode': 420,
                                                        'sha256': '6333a93b42bab7baf53a832785f4ae370c80779b39f64cae7820afc0257e11ac'},
 'usr/lib/cloudstick-installer/manager/compatibility.py': {'mode': 420,
                                                           'sha256': 'd774e4260dd5deb92b8ed122130b4e70b296f899de348536f664976c70940b49'},
 'usr/lib/cloudstick-installer/manager/connection_routes.py': {'mode': 420,
                                                               'sha256': '4ed5a11cb91940fb2d48b64c97f45f46209b806bb1110bd2a9d19ccb52c07d5d'},
 'usr/lib/cloudstick-installer/manager/dashboard.py': {'mode': 420,
                                                       'sha256': 'ec5dd45dda9ecd33c739cded216997a704640df734720d690cf69e87c9a267a3'},
 'usr/lib/cloudstick-installer/manager/dashboard_ui.py': {'mode': 420,
                                                          'sha256': '995fe8d05d6f48c4187dac9ea53f1dd366a34664606afa1cfcaeb71152ad589f'},
 'usr/lib/cloudstick-installer/manager/device_integration.py': {'mode': 420,
                                                                'sha256': 'c6763ae20316fb5a7d122ab7e4db1e34035c0d814fd1067a178857e537011a39'},
 'usr/lib/cloudstick-installer/manager/device_registry.py': {'mode': 420,
                                                             'sha256': '917ee508e2acece89831a20128f06ff4739812154d572a87f494206ef82076a6'},
 'usr/lib/cloudstick-installer/manager/devices_ui.py': {'mode': 420,
                                                        'sha256': '9789ce4eecc7167301a658395bfa751010cd3c16e78cd7ec0167d5d5e669be8d'},
 'usr/lib/cloudstick-installer/manager/discovery.py': {'mode': 420,
                                                       'sha256': '0b8a61fc7a053e165fbbaeef578d88e9e3d25e35915857d63afed153a7144426'},
 'usr/lib/cloudstick-installer/manager/icons.py': {'mode': 420,
                                                   'sha256': '06b09fb07cda537671a96a5870c4d6f78b2dbacef85577eafaa4013f13c466ab'},
 'usr/lib/cloudstick-installer/manager/package_receiver.py': {'mode': 420,
                                                              'sha256': '9850eca442f2a7a5da5c17835e067537cd68c1a4dfabcacad409bab3451cc82b'},
 'usr/lib/cloudstick-installer/manager/package_transfer.py': {'mode': 420,
                                                              'sha256': '017ea1e3953d0505ee7289bee4404f3738cf922c18c1236036a74f52ec96f589'},
 'usr/lib/cloudstick-installer/manager/qml/Files.qml': {'mode': 420,
                                                        'sha256': '9314a04f5fb49dee633508e6d7b918425e0935186de8d4e2cb2985725d85468d'},
 'usr/lib/cloudstick-installer/manager/qml/Installation.qml': {'mode': 420,
                                                               'sha256': 'e3f0cc50b8d95d3af0fbd7a98ddc02bb4fdfa95df0d2a533b7ae85d1d6ecd6d3'},
 'usr/lib/cloudstick-installer/manager/qml/Main.qml': {'mode': 420,
                                                       'sha256': '5d237ba5aad83e1355cbd25b707459bc69f1098a1ec38fd602a828d59c2e4090'},
 'usr/lib/cloudstick-installer/manager/qml/Terminal.qml': {'mode': 420,
                                                           'sha256': 'bab2810649a84d940963ceacc1dc624eca078e2a821ea906739275ddb0757daa'},
 'usr/lib/cloudstick-installer/manager/qt_dashboard.py': {'mode': 420,
                                                          'sha256': '2a3ef98b9dd00ba065fb20a3e7e28ec26c14233cdd37c61b455ab1b48d8b84ce'},
 'usr/lib/cloudstick-installer/manager/qt_files.py': {'mode': 420,
                                                      'sha256': '8ea152f37721bd09c042508cf68bec102683b65e7ef2786045cf93a1abca33a8'},
 'usr/lib/cloudstick-installer/manager/qt_installation.py': {'mode': 420,
                                                             'sha256': 'cb3d5f9e2d937097d2fd8f8742d8077e2606d60f42be4fd33a0b8d6d0338a889'},
 'usr/lib/cloudstick-installer/manager/qt_terminal.py': {'mode': 420,
                                                         'sha256': '4fcfce99e06129cc0c31f8861d41cd9076930c181b6402bfc55a28eee5ba1913'},
 'usr/lib/cloudstick-installer/manager/remote_session.py': {'mode': 420,
                                                            'sha256': 'e8fc038e31a0ea4c1c9557ff7e9422a2f92310e0fe6ead7fab805b7e73f6f79b'},
 'usr/lib/cloudstick-installer/manager/requirements-sftp.txt': {'mode': 420,
                                                                'sha256': '1119bdf9becc30fcf542b88be325404e3123058d758e7b2da064c92e0f2c468c'},
 'usr/lib/cloudstick-installer/manager/service_control.py': {'mode': 420,
                                                             'sha256': '60793519d67ca3334413682730e22ba1ab0111e038aa17d7bd8459f7ffc4e05a'},
 'usr/lib/cloudstick-installer/manager/session_cli.py': {'mode': 420,
                                                         'sha256': 'f3eae5f589dddd4ad02f01508fd2ddc25193b467db84c3fc844073a6539639c5'},
 'usr/lib/cloudstick-installer/manager/sftp_policy.py': {'mode': 420,
                                                         'sha256': 'e3cdc361a01c420c59af9d0168b00ad8e07cacc250e649dab7fcee186735a506'},
 'usr/lib/cloudstick-installer/manager/sftp_session.py': {'mode': 420,
                                                          'sha256': '9cbf21b4e7cf3c05e50d799169ffe73e3fd3b9b40175ddc2d63ad120eebd8004'},
 'usr/lib/cloudstick-installer/manager/sftp_transfer.py': {'mode': 420,
                                                           'sha256': '40e44ae597b788daea62d87406504ad893f988669cacb14cef470ef26d0f8e05'},
 'usr/lib/cloudstick-installer/manager/ssh_askpass.py': {'mode': 493,
                                                         'sha256': 'e1fd603186b74ca87f0018b6a5c687835c140d4f0b71113cc3b99385adb3e665'},
 'usr/lib/cloudstick-installer/manager/ssh_auth.py': {'mode': 420,
                                                      'sha256': 'b200aa30a4b0ea28e407aba0a4ba89ee28a7c923cfcde8182539ae582e2c20dd'},
 'usr/lib/cloudstick-installer/manager/ssh_connection.py': {'mode': 420,
                                                            'sha256': 'c0432ba525c82d24758b090c2c2aa10ce5b4f46399948c5d4b3d3b6c6ed188c7'},
 'usr/lib/cloudstick-installer/manager/system_monitor.py': {'mode': 420,
                                                            'sha256': 'a58a4e424737ddefaf4aa56f46e84411de988800a2b0d872099e9bab84716fb0'},
 'usr/lib/cloudstick-installer/manager/terminal_assets/ASSET-MANIFEST.json': {'mode': 420,
                                                                              'sha256': 'd77f30ddcbcdee647a96ae5fcf15f8898d2a5eae1fd60768f826219d00fed512'},
 'usr/lib/cloudstick-installer/manager/terminal_assets/index.html': {'mode': 420,
                                                                     'sha256': '4aa008377695aa37f0f79fcf47c9aa623faf65bd7eb7258df7fed007e4029b07'},
 'usr/lib/cloudstick-installer/manager/terminal_assets/terminal.css': {'mode': 420,
                                                                       'sha256': '8dc88a93b2a001ff11e9b1f767e8bc668fb1426007660013f1fe0d0791b47a97'},
 'usr/lib/cloudstick-installer/manager/terminal_assets/terminal.js': {'mode': 420,
                                                                      'sha256': 'a6a91bc66d973bce3cef29dfda8b0a914741c622d1211922b8ddaa0cd4f8fa2c'},
 'usr/lib/cloudstick-installer/manager/terminal_assets/vendor/addon-fit/LICENSE': {'mode': 420,
                                                                                   'sha256': 'e256f01188af527e4d06d21d06fbf785ae9c50d4b328bf03cbe0ba7f0aa4228f'},
 'usr/lib/cloudstick-installer/manager/terminal_assets/vendor/addon-fit/addon-fit.js': {'mode': 420,
                                                                                        'sha256': 'ba3ea256ce0620a0992a197d6c9baea64823fc93d8da07a9e366ca9943c18527'},
 'usr/lib/cloudstick-installer/manager/terminal_assets/vendor/xterm/LICENSE': {'mode': 420,
                                                                               'sha256': 'b569f629d00f2626a8100df2a1798210535621e42164dfd426a6fe5aac7b0ccd'},
 'usr/lib/cloudstick-installer/manager/terminal_assets/vendor/xterm/xterm.css': {'mode': 420,
                                                                                 'sha256': '854a7c0fb70e8b1a083c16797ab827299fb18744f5ad34f227b48337e33293c6'},
 'usr/lib/cloudstick-installer/manager/terminal_assets/vendor/xterm/xterm.js': {'mode': 420,
                                                                                'sha256': '14903579ff54664cd72f8e8699e6961a6272c21863ec1c3b118cdc8af5d4a972'},
 'usr/lib/cloudstick-installer/manager/terminal_session.py': {'mode': 420,
                                                              'sha256': 'd6e5ea2489897bc9f42114c4e0c5bcb77fe31ffdb68cacd234e06d239c497a31'},
 'usr/lib/cloudstick-installer/manager_launcher.py': {'mode': 420,
                                                      'sha256': 'f8542818fd17da4ec6493ff7ea433acf57dee4fdfab3a0a330ca9d667aea7c31'},
 'usr/lib/cloudstick-installer/manifest.json': {'mode': 420,
                                                'sha256': '23533f9769f311371ec88f19fc5ab8ff9f05d01af002b93ae604f890d1bc5dfc'},
 'usr/lib/cloudstick-installer/payload/etc/systemd/system/cloudstick-backup-status.service': {'mode': 420,
                                                                                              'sha256': '32aabb171a3dee76e426747665d0e4840dfb1ead88f41027d419060265fb5419'},
 'usr/lib/cloudstick-installer/payload/etc/systemd/system/cloudstick-backup-status.timer': {'mode': 420,
                                                                                            'sha256': 'dad7df2d07779d032e99486300ff15eaa41a71fe2177b764a60ca4f107ce2ff1'},
 'usr/lib/cloudstick-installer/payload/etc/systemd/system/cloudstick-clock.service': {'mode': 420,
                                                                                      'sha256': 'd06f948ead28f7a8c0c66605d5231e9bcbbae8d2c8a94dac321d67e815a784cd'},
 'usr/lib/cloudstick-installer/payload/etc/systemd/system/cloudstick-clock.service.d/guardian.conf': {'mode': 420,
                                                                                                      'sha256': 'e9c23bd03e6adec880a7591b1c680c5bff370e54df92c65b4c3e327700b4a2b3'},
 'usr/lib/cloudstick-installer/payload/etc/systemd/system/cloudstick-clock.timer': {'mode': 420,
                                                                                    'sha256': '3e172b76b85a9582596b67ef314ec86f40c34d2faf8b269c2b46439297b6584c'},
 'usr/lib/cloudstick-installer/payload/etc/systemd/system/cloudstick-clock.timer.d/interval.conf': {'mode': 420,
                                                                                                    'sha256': 'd88839a4c9ee9feb1296ffa397e3e71182169b9d3163493ebfa91e2906a4ca82'},
 'usr/lib/cloudstick-installer/payload/etc/systemd/system/cloudstick-direct-refresh.service': {'mode': 420,
                                                                                               'sha256': '9c58f83912fca0092a23218fc228c64a561dc4018fd8076b7fad35a481a98aba'},
 'usr/lib/cloudstick-installer/payload/etc/systemd/system/cloudstick-direct-refresh.timer': {'mode': 420,
                                                                                             'sha256': '67fcdde1f69956afbe482d3a066ef3762c89dddf4e1129038fe74f10595c24fe'},
 'usr/lib/cloudstick-installer/payload/etc/systemd/system/cloudstick-direct-ui.service': {'mode': 420,
                                                                                          'sha256': '61c77e34a1716fe476bc0109854c6918da3736477f53128e6eaaef5431c22246'},
 'usr/lib/cloudstick-installer/payload/etc/systemd/system/cloudstick-gadget.service': {'mode': 420,
                                                                                       'sha256': '951e10fd037ae5c8390175b12056394626e7cbbcdcb1be374e8b23569dfe8f90'},
 'usr/lib/cloudstick-installer/payload/etc/systemd/system/cloudstick-gadget.service.d/desktop-pause.conf': {'mode': 420,
                                                                                                            'sha256': 'b135882847d06587aee1ea886bf177cedbced1c1eec05f74f57caedccc64fa36'},
 'usr/lib/cloudstick-installer/payload/etc/systemd/system/cloudstick-guardian.service': {'mode': 420,
                                                                                         'sha256': '948e3df2bb313277b89e006a926a0f820871790acd191360f739977c099ce0ff'},
 'usr/lib/cloudstick-installer/payload/etc/systemd/system/cloudstick-guardian.service.d/recovery.conf': {'mode': 420,
                                                                                                         'sha256': '3dbd3149f0fea5dc2aa0a659b30ed76b123e41bd0f7458a2397c5a497bf004ff'},
 'usr/lib/cloudstick-installer/payload/etc/systemd/system/cloudstick-guardian.service.d/wifi-timeout.conf': {'mode': 420,
                                                                                                             'sha256': '76bf68c075f4f519770085b67ccd7e8e4a0c1a87a494a4c360c24db9dd388fa3'},
 'usr/lib/cloudstick-installer/payload/etc/systemd/system/cloudstick-guardian.timer': {'mode': 420,
                                                                                       'sha256': 'c96d8d8356e182849d771ed82746c2201bed6b85e844bd139b999c34d1c4e093'},
 'usr/lib/cloudstick-installer/payload/etc/systemd/system/cloudstick-maintenance.service': {'mode': 420,
                                                                                            'sha256': 'd5ee894eadc305f17c422bd6c1b867a9cf53cee6032552eee1fa88497188247b'},
 'usr/lib/cloudstick-installer/payload/etc/systemd/system/cloudstick-maintenance.socket': {'mode': 420,
                                                                                           'sha256': 'fd18026b055e112171c6c78b69d767e51e569c4e2f62d844f8e0e5a2487521ed'},
 'usr/lib/cloudstick-installer/payload/etc/tmpfiles.d/cloudstick-direct.conf': {'mode': 420,
                                                                                'sha256': '8c0b097b030ef854e90fa2a5d864bbbb99294ae2812e3d3034405f448ec48233'},
 'usr/lib/cloudstick-installer/payload/home/pi/cloudstick-direct-v2/server.py': {'mode': 420,
                                                                                 'sha256': '3f019348f60be3c313a4322866dba88c1cdca3d9b0603ccede7e43958dd2a823'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-guardian/guardian.py': {'mode': 420,
                                                                              'sha256': 'bb4f106e29da2fb09b98f9f3aa6ac07c53db4abb70b170160829db01f7472ed4'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-guardian/storage_manager.py': {'mode': 420,
                                                                                     'sha256': 'd55a72176c2497d4c3f2c864a153d9657f7ade4f356b7ac4762751c5c5152ea5'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-guardian/web_auth.py': {'mode': 420,
                                                                              'sha256': '3e11a8fff785a88250e2b74620e654b43d5ff5a82b417eb7c0a2f991f25ceefc'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-guardian/wifi_controller.py': {'mode': 420,
                                                                                     'sha256': '68a9f2cad6193c1137bba0fb53a411ede4176e33569fd76cff834f4a4a61fb83'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-guardian/wifi_decision.py': {'mode': 420,
                                                                                   'sha256': 'd929f7ca6c3e0ea147b0fa1d45b3db1e32a6c5ddc4535b6d47360d88293489dc'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-guardian/wifi_selection.py': {'mode': 420,
                                                                                    'sha256': 'c2cba97b814cc94b3b81b5478d8fc23c22939d16b7ee3ed8098998bec24aa923'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-maintenance/server.py': {'mode': 420,
                                                                               'sha256': 'c299882445b34114c27aba0c61a288e5c52f803695d86696508f4cb767f7a8af'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-storage/CloudStick_Storage_Stage04.py': {'mode': 420,
                                                                                               'sha256': '7a6e5a10c29565a622049e9837e2bc4db730c0606cc34d08cb887ed0d7790294'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-storage/CloudStick_Storage_Stage07.py': {'mode': 420,
                                                                                               'sha256': '554dcc174bb8cce4942fe2da6c02573058b2f94c030b2edc6de009c2868c1840'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-storage/CloudStick_Storage_Stage09.py': {'mode': 420,
                                                                                               'sha256': '2d68a772ab34b2c8349b9e03b12b6d2f5274dfbb543078262d821f600da13b84'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-storage/backup-release-v1/backup_executor.py': {'mode': 420,
                                                                                                      'sha256': '5ab79e991dc2ab84c0dc364d298ff8feb0ece0dd083db94f5baaec11d2a18f9d'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-storage/backup-release-v1/backup_executor_pins.json': {'mode': 420,
                                                                                                             'sha256': '375377b9560c2de06fd50fbe49850237d0b907ef53dbd6502afe1af60e9a92ad'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-storage/backup-release-v1/file_backup.py': {'mode': 420,
                                                                                                  'sha256': '1cf14efaf661fa8dbd7400ff777e8a550ed3600ddc3b3976e51dac1439e1db58'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-storage/backup-release-v1/test_integration.py': {'mode': 420,
                                                                                                       'sha256': 'd1484682fdafffede62b6a6fa50e422e86d58e3e9b413d6aea889567eb1d2119'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-storage/backup_catalog.py': {'mode': 420,
                                                                                   'sha256': '6ad95d9535d6feb03676e42c8041b0bd98602384d7554753790045220d075a24'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-storage/coordinator.py': {'mode': 420,
                                                                                'sha256': '981e1e5e5d89fd6c8bea725c7bd0c61fb0f37993ba0187802179272774401321'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-storage/file_backup.py': {'mode': 420,
                                                                                'sha256': '8b7336e3a971128d0db01b75bc397066e99d6453d31ce1400a867dcfd88630df'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-storage/publish_backup_status.py': {'mode': 420,
                                                                                          'sha256': 'dc2f19379a603e476116e49f903ce070778798a34cbfcba519ab690c037474ec'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-storage/restore-release-v1/candidate_core.py': {'mode': 420,
                                                                                                      'sha256': 'e8f1859cbc7c2180e89ca4eaebe5ef499f08f3fac76445a18964b3b40fe618de'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-storage/restore-release-v1/pins.json': {'mode': 420,
                                                                                              'sha256': '3723c281a8abf2ab6f224357bcb5abf18b87a836fb56d98e46fbf7f6a3793806'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-storage/restore-release-v1/restore_candidate.py': {'mode': 420,
                                                                                                         'sha256': '2abcdb1c22d876eae7488b6afb5ae7b4ee8958472fddac2ffc91ab7364f4fe46'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-storage/restore-release-v1/test_candidate.py': {'mode': 420,
                                                                                                      'sha256': 'd626daf7c1d05e1f635381564f3069b6175727b0bd732e8ee1d0e334e4986f44'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick-storage/storage_core.py': {'mode': 420,
                                                                                 'sha256': '1828e95f68473ed22e01324872f7f7136af616379f12a60425e745b5dbb6fd88'},
 'usr/lib/cloudstick-installer/payload/opt/cloudstick/desktop_mode.py': {'mode': 420,
                                                                         'sha256': '8b32ee432fd654cfe5f1a00d9e996524b9a2b4f315d9d6725d248ddb8c8484ff'},
 'usr/lib/cloudstick-installer/payload/usr/local/lib/cloudstick/clock_recovery.py': {'mode': 420,
                                                                                     'sha256': '1cad0c9dfb176c3b98d3fe23d9984ce93a2bdf4abf525894e124d994fe0ae57a'},
 'usr/lib/cloudstick-installer/payload/usr/local/lib/cloudstick/publish_clock.py': {'mode': 420,
                                                                                    'sha256': '5158de5bed449d478b392b9694fd0de8a5c82f2a22df9b5d179b6bdcdae07fc3'},
 'usr/lib/cloudstick-installer/payload/usr/local/sbin/cloudstick-direct-refresh': {'mode': 493,
                                                                                   'sha256': '5ce666def317fca2ef4dd0cef15b57414c6366262485cfbbff971afab7f70983'},
 'usr/lib/cloudstick-installer/payload/usr/local/sbin/cloudstick-maintenance': {'mode': 493,
                                                                                'sha256': '24c65d0c49b07f3a9836d03b25750c7f2f747a2565177011e7acf0f996246bf8'},
 'usr/lib/cloudstick-installer/provision.py': {'mode': 420,
                                               'sha256': '365c2fe7ddafcc458662138fb5cfe8c95513dea06d893cd1bfab905d6413248b'},
 'usr/lib/cloudstick-installer/setup/PROGRESS.md': {'mode': 420,
                                                    'sha256': '853d8369d2e850cf4288901c2086afeb751a39818394c74c7a918d4aefecb018'},
 'usr/lib/cloudstick-installer/setup/admin.py': {'mode': 420,
                                                 'sha256': 'f4f5bd96ed2e5858bdf2499579889f1197c0ab85db966eb482c3693c2a873f92'},
 'usr/lib/cloudstick-installer/setup/admin_helper.py': {'mode': 420,
                                                        'sha256': '3abf9f5d7e4a0d96c04a02aa53455173b968282026720f5bec6fc3890515b08a'},
 'usr/lib/cloudstick-installer/setup/boot_config.py': {'mode': 420,
                                                       'sha256': '5bda6599941fac9c8c4df299ed7228e0049fd2213ac925849e88fd9bb2f5ced6'},
 'usr/lib/cloudstick-installer/setup/boot_install.py': {'mode': 420,
                                                        'sha256': '5556e3c263ad37ba4abc83cc8cdbfedf6b43f5e741888f9187c956b3ff349205'},
 'usr/lib/cloudstick-installer/setup/boot_mode.py': {'mode': 420,
                                                     'sha256': '4825038e9d9c06fb98dfea70076f2329d4a58a601e3e71af945644576375e6bd'},
 'usr/lib/cloudstick-installer/setup/boot_readiness.py': {'mode': 420,
                                                          'sha256': 'a7c12078ce11c65c3b740c6b8d677d65f00c81a1c0a8da703bcb5ea3ada6b7fc'},
 'usr/lib/cloudstick-installer/setup/boot_writer.py': {'mode': 420,
                                                       'sha256': '8363dab2bc2d7dc1d9e1508629487c7ca443ac32a4a1922f649b14a8c3e9ec89'},
 'usr/lib/cloudstick-installer/setup/console_launcher.py': {'mode': 420,
                                                            'sha256': 'a045a054052958fa490202b3f0892143ef5cab3e7ad127e63f1af0d9e6b5b4d4'},
 'usr/lib/cloudstick-installer/setup/dependencies.py': {'mode': 420,
                                                        'sha256': 'd531903dcedab9eff46abf5c284801c2e020c249ea4c6f9f2466cab416f18702'},
 'usr/lib/cloudstick-installer/setup/engine.py': {'mode': 420,
                                                  'sha256': '22035cb46dd83459bdef7ac0dd2aba5edfedc2a7434e1fde041759590c98e35a'},
 'usr/lib/cloudstick-installer/setup/executor.py': {'mode': 420,
                                                    'sha256': '34dd2c4ef0d7c72d908a5f8bdba80a5a29edb3ceaafa9e4c5861f8150d965178'},
 'usr/lib/cloudstick-installer/setup/filen_activate.py': {'mode': 420,
                                                          'sha256': '6b8501079b21d9435598c38caf5090d5420a69bc624841289e919d4ac5ddc3e9'},
 'usr/lib/cloudstick-installer/setup/filen_auth.py': {'mode': 420,
                                                      'sha256': '276e823fda4c5dfb0b618fd4404ddedbad4cefac08734fc2849b4be53947899d'},
 'usr/lib/cloudstick-installer/setup/filen_deploy.py': {'mode': 420,
                                                        'sha256': '4b1e84fe2830d629552ca41f287e4e261e223ef96866988f44dd466c5ffdc00a'},
 'usr/lib/cloudstick-installer/setup/filen_download.py': {'mode': 420,
                                                          'sha256': 'f1461556aec760a6a3059878c4bda1281c71a492a896b8678ab4c1520a395202'},
 'usr/lib/cloudstick-installer/setup/filen_install.py': {'mode': 420,
                                                         'sha256': '8b59ae65b786bc0e851bbd0e79b0f48754c07a5b1f7eca5dac43fb36c52bf77a'},
 'usr/lib/cloudstick-installer/setup/filen_profile.py': {'mode': 420,
                                                         'sha256': '8d2a86092fe75ea3dcf57d458526a88787adea6a81fb65e46d1ee56201faba7e'},
 'usr/lib/cloudstick-installer/setup/filen_service.py': {'mode': 420,
                                                         'sha256': '9f7ce18a307de1cc13b4ebfce7c54a740645e47a039262de865a089af40f60b7'},
 'usr/lib/cloudstick-installer/setup/filen_setup.py': {'mode': 420,
                                                       'sha256': 'faed6ec5993bb107ad56cb2efab18a8e5d09e6cca653368974af59e5b7383370'},
 'usr/lib/cloudstick-installer/setup/local_install.py': {'mode': 420,
                                                         'sha256': '427b60f653234893035025bbd3f488980da2204aa6a12ba3c6d8bedb0ff223d4'},
 'usr/lib/cloudstick-installer/setup/local_postconditions.py': {'mode': 420,
                                                                'sha256': 'dd841cfc75240ba0593ba91c880d7057feec9cca2b97ec68680d9a0579c503ec'},
 'usr/lib/cloudstick-installer/setup/package_install.py': {'mode': 420,
                                                           'sha256': '7df999301031c2f5e05227170408182d8b368cf7fb3b2d381a677c41807bf51c'},
 'usr/lib/cloudstick-installer/setup/privileged_helper.py': {'mode': 420,
                                                             'sha256': '0fe1ae09de0101cb385ec8483caa12bc0b16c5669eea2d36f528770d7b15e5b7'},
 'usr/lib/cloudstick-installer/setup/provision_bridge.py': {'mode': 420,
                                                            'sha256': 'e943eff5e4771bd3602c862d5eca27448133a928a0d33b7191af834ca92e7d0b'},
 'usr/lib/cloudstick-installer/setup/recovery.py': {'mode': 420,
                                                    'sha256': '045ee2ce0dde1879d07def2569271d3518ecbfdb6429fc6616400df40f33fe20'},
 'usr/lib/cloudstick-installer/setup/tailscale_activate.py': {'mode': 420,
                                                              'sha256': '0f94371229549b99a919a45afabaa54b8c3a7c89d30ad8c45a37ece6e5c0d63b'},
 'usr/lib/cloudstick-installer/setup/tailscale_install.py': {'mode': 420,
                                                             'sha256': '2e4424395ef54321728d44585c4d14a9d7c5345f721f8bcc2e067e3ac2694279'},
 'usr/lib/cloudstick-installer/setup/tailscale_package.py': {'mode': 420,
                                                             'sha256': '2d7efa1a16fb354c74bd8c2c1e9ee851c28ade3b4c7306c42dd5dc50332293b6'},
 'usr/lib/cloudstick-installer/setup/tailscale_repository.py': {'mode': 420,
                                                                'sha256': 'f80bafb115bbb4052e9c7eb45b7edc57e749a232c92099da19d06a78a51b5313'},
 'usr/lib/cloudstick-installer/setup/tailscale_setup.py': {'mode': 420,
                                                           'sha256': '85475a575e4de7326f9a09122f94ef982dc1b9a58585fe2499fe392a539e4113'},
 'usr/lib/cloudstick-installer/setup/unified_install.py': {'mode': 420,
                                                           'sha256': '136eb6b314410314aeaa91d07776103e50cbfe417ce54692440c52a3f317a059'},
 'usr/lib/cloudstick-installer/setup/wizard.py': {'mode': 420,
                                                  'sha256': 'cdf6d1a67b18fd6da1a62a5c5c08abce15c0f9b2f9aba8cab3968e4204a13f99'},
 'usr/lib/cloudstick-installer/setup/workflow.py': {'mode': 420,
                                                    'sha256': '1bc0ca205fc6186bd49137ae83d325ef169d27cd19d0161d9b60087fe7b604e8'},
 'usr/lib/cloudstick-installer/setup_entry.py': {'mode': 420,
                                                 'sha256': '9170d66efb69ce2ef3ad23bb0c519315f9bc132bda60c666be6d080bc88efe93'},
 'usr/lib/cloudstick-installer/systemd-reference/cloudstick-preflight@.service': {'mode': 420,
                                                                                  'sha256': 'a2a4b42922a479c44938766c794c06d4572f08f681942932016ffadca23164ce'},
 'usr/lib/cloudstick-installer/tools/launch_manager.py': {'mode': 420,
                                                          'sha256': '9bdda668db6ee95639e47040544acd721bd17df945fed95165d6b8a8e207fc24'},
 'usr/lib/cloudstick-installer/tools/ssh_context.py': {'mode': 420,
                                                       'sha256': 'd4e1c2027d532ed192c79dde4679a8539fcf9b12358e13812c1f729bac78cd27'},
 'usr/share/applications/cloudstick-manager.desktop': {'mode': 420,
                                                       'sha256': '8740b1205210bf5a84bf06de70996d33aca0e6e3d1d8156023cd80c0a2092dad'},
 'usr/share/applications/cloudstick-setup.desktop': {'mode': 420,
                                                     'sha256': '85bf14e9ca75ce0504cb533ff7e4f084853d77737b9d6c19c77a08bd3fcb3e94'}}


def inventory_record(name, record):
    require(type(name) is str and name and not name.startswith("/")
            and all(p not in ("", ".", "..") for p in name.split("/")))
    require(type(record) is dict and set(record) == {"sha256", "mode"}
            and type(record["mode"]) is int and record["mode"] in (0o644, 0o755)
            and type(record["sha256"]) is str and re.fullmatch(r"[a-f0-9]{64}", record["sha256"]))


# Local virtual qualification only. Preserve the original package inventory.
FRESH_RELEASE = {
    "schema": 1,
    "product": "cloudstick-installer",
    "architecture": "all",
    "version": "0.6.0+candidate3.fresh13",
    "filename": "cloudstick-installer_0.6.0+candidate3.fresh13_all.deb",
    "source_commit": "000a42cdd1992354bc17581463651e62baddfe4d",
    "size": 351688,
    "sha256": "4dd7743292eb4494a697db2b6753a67d853eb08d4c45f25050b7d683c79ba4f8"
}
FRESH_HASHES = {
    "payload/opt/cloudstick-maintenance/server.py": "58a3ff95e68db2cce0fec9fd7f7a59e43a3c6aafbf92aa242341f7c573a33c88",
    "payload/etc/systemd/system/cloudstick-maintenance.service": "71479910f7b36e678dcc010ce677da76094efa7888f31b42b298296d5f1993d5",
    "payload/opt/cloudstick-storage/publish_backup_status.py": "73d0b24a88a6caab06ec5baae79296bfab072dca44ac01ec35de46893032928c",
    "payload/opt/cloudstick-guardian/storage_manager.py": "b08a76a215a9d2f13c1d2227fc36d73c5225ed5a27c51abce0ef47cb9453889d",
    "payload/etc/systemd/system/cloudstick-backup-status.service": "570d42fbbb8b2f5b6739aa4ef6ad2d361a11dda481245dffa20773152fa17604",
    "setup/filen_destination.py": "c7238092f83d0ce2b89ce9c8fa96cce0acb339d826c68b66290742c2440a5b64",
    "setup/filen_service.py": "cb264d0f35324b9814d34697e4e5709af822e5e83cc9889771b44c837d85ae3d",
    "manifest.json": "4ba8bd0b9669ef01b8daa25f7cbf166268c1d2ad6d9bf1782acc9f1d3042f6c8",
    "payload/etc/systemd/system/cloudstick-direct-ui.service": "82c37f13d3db29fbe28d49deed4170dd9197c7c982ae4f53d0d00f6b771f0e28",
    "payload/home/pi/cloudstick-direct-v2/server.py": "5f6e927c71b200fcb74ef4c6e10dc0c23d6e3a0f837e8121ff6f26780200af87",
    "payload/opt/cloudstick-guardian/guardian.py": "715f73c54a99ea8986d8168d3d751e7681a9e8cf0a82855a20c12be0d2c7eef3",
    "payload/opt/cloudstick-guardian/wifi_controller.py": "ac5244b2f1aaa0d298424db8edb55da532301a0193d579965284fb2d59f1d2a2",
    "payload/opt/cloudstick-guardian/wifi_selection.py": "53568d4143c6d3f24875b2a7a899adcd2f38d3e05ddf035f9e9cc7c0378192e4",
    "payload/opt/cloudstick-storage/restore-release-v1/restore_candidate.py": "23c09fe43fc4f0b6cdaeedb8facc683fda12b8167d03b3a8fc712a0d6e6099fe",
    "provision.py": "690c9a3a3e4c8b067d11829ac86e5562b0326a5b2df0cf7139845da0149c366b",
    "setup/local_postconditions.py": "e5acdd54211ad4a047cc496026cb1085dfffe26b75efa00c9c7aebbd5d36f1eb"
}


RADIO_HASHES = {
    "payload/etc/systemd/system/apt-daily-upgrade.service.d/90-radio.conf": "b671b0ad72c67f2a19bfdbe99a872255c3b53bf18b05e7d2ee58a02e1584ba59",
    "payload/etc/systemd/system/apt-daily.service.d/90-radio.conf": "b671b0ad72c67f2a19bfdbe99a872255c3b53bf18b05e7d2ee58a02e1584ba59",
    "payload/etc/systemd/system/cloudstick-direct-refresh.service.d/90-radio.conf": "b671b0ad72c67f2a19bfdbe99a872255c3b53bf18b05e7d2ee58a02e1584ba59",
    "payload/etc/systemd/system/cloudstick-filen-usb.service.d/90-radio.conf": "b671b0ad72c67f2a19bfdbe99a872255c3b53bf18b05e7d2ee58a02e1584ba59",
    "payload/etc/systemd/system/cloudstick-gadget.service.d/90-radio.conf": "b671b0ad72c67f2a19bfdbe99a872255c3b53bf18b05e7d2ee58a02e1584ba59",
    "payload/etc/systemd/system/cloudstick-guardian.service.d/90-radio.conf": "b671b0ad72c67f2a19bfdbe99a872255c3b53bf18b05e7d2ee58a02e1584ba59",
    "payload/etc/systemd/system/cloudstick-maintenance.service.d/90-radio.conf": "b671b0ad72c67f2a19bfdbe99a872255c3b53bf18b05e7d2ee58a02e1584ba59",
    "payload/etc/systemd/system/cloudstick-radio.service": "7b3963e607b111aff8327b4f373d6306e69fed178e4ab34b5b8af05ecf8839e8",
    "payload/etc/systemd/system/cloudstick-radio.timer": "30ff34a522a9d3890cbf1d5c5769993a5921c915323d57c1e1a7537795dbd601",
    "payload/etc/systemd/system/cloudstick-sd-finalize.service.d/90-radio.conf": "b671b0ad72c67f2a19bfdbe99a872255c3b53bf18b05e7d2ee58a02e1584ba59",
    "payload/opt/cloudstick-guardian/guardian.py": "715f73c54a99ea8986d8168d3d751e7681a9e8cf0a82855a20c12be0d2c7eef3",
    "payload/opt/cloudstick-storage/CloudStick_Storage_Stage04.py": "a50e51f0b9384c49c51e7b32c044a75dcafab00f1cc5357bfbe8a376af6d54b6",
    "payload/opt/cloudstick-storage/CloudStick_Storage_Stage07.py": "21bf1c77b078e2ba50958b3f5481b6e70ae9887ebbd8d7141b093f9b6889a8b7",
    "payload/opt/cloudstick-storage/CloudStick_Storage_Stage09.py": "e96ec08ca36af82c99caa0bb4c156fb8df851d6b6229366b6b08514a5d8e63ff",
    "payload/opt/cloudstick-storage/backup-release-v1/backup_executor_pins.json": "3c16772d799264111ed88ea1bdfa6df5c236d2db978e41bc2c1b7172e92034b4",
    "payload/opt/cloudstick-storage/coordinator.py": "1b1342a0962e18f09d4758ed2fe219b6f6e710a87f16fa62be755e0bf83e6173",
    "payload/opt/cloudstick-storage/restore-release-v1/pins.json": "6debbf636ccf2511e57198fbd99f7c0b463f66e504c179363f3034b51ad78c62",
    "payload/usr/local/sbin/cloudstick-direct-refresh": "786a4ca80cde4ee78d1d5ed9dad530821c8ae9af934250a113d249982d411767",
    "payload/etc/systemd/system/packagekit.service.d/90-radio.conf": "b671b0ad72c67f2a19bfdbe99a872255c3b53bf18b05e7d2ee58a02e1584ba59",
    "payload/opt/cloudstick-guardian/radio_recovery.py": "d867cf61186f9c953ff38c9be835ca11ed045325a879fb422e6efa2c3f6abef0",
    "payload/opt/cloudstick-guardian/wifi_controller.py": "af2ebe9fc04878dd22443a3bfe58fb740da9865b158364a698e99cf571971f6d",
    "manifest.json": "d2026246ab8400f39db8a992bf03274276ae84a2b7b028418c565b361a096d9b"
}
FRESH_HASHES.update(RADIO_HASHES)


def fresh_inventory():
    files = CANDIDATE3_FILES.copy()
    for name, checksum in FRESH_HASHES.items():
        path = 'usr/lib/cloudstick-installer/' + name
        files[path] = dict(files.get(path, {'mode': 0o644}), sha256=checksum)
    return files


def release_identity(release):
    require(type(release) is dict and set(release) == IDENTITY_KEYS | {"sha256", "size", "filename"})
    require(type(release["schema"]) is int and release["schema"] == 1 and release["product"] == "cloudstick-installer"
            and release["architecture"] == "all" and type(release["version"]) is str
            and re.fullmatch(r"[a-zA-Z0-9.+~-]+", release["version"])
            and re.fullmatch(r"[a-f0-9]{40}", release["source_commit"])
            and re.fullmatch(r"[a-f0-9]{64}", release["sha256"])
            and type(release["size"]) is int and 0 < release["size"] <= ARCHIVE_CAP
            and release["filename"] == "cloudstick-installer_" + release["version"] + "_all.deb")
    return {k: release[k] for k in IDENTITY_KEYS}


def pinned_release(release):
    release_identity(release)
    if release == FRESH_RELEASE:
        return
    require(release["version"] == "0.6.0+candidate3"
            and release["source_commit"] == "2db303a2be9d0921957c6d18ecc0018151c66830"
            and release["size"] == PACKAGE_SIZE and release["sha256"] == PACKAGE_SHA,
            "Unknown Pi core package")


def unpack_inert(raw, name):
    """Bounded in-process decompression, no subprocesses or extraction capability."""
    if name.endswith(".xz"):
        decoder = lzma.LZMADecompressor(format=lzma.FORMAT_XZ, memlimit=64 * 1024**2)
        result = decoder.decompress(raw, max_length=TAR_CAP + 1)
        require(decoder.eof and not decoder.unused_data, "Invalid or oversized xz stream")
    elif name.endswith(".gz"):
        decoder = zlib.decompressobj(31)
        result = decoder.decompress(raw, TAR_CAP + 1)
        require(decoder.eof and not decoder.unused_data and not decoder.unconsumed_tail,
                "Invalid or oversized gzip stream")
    else:
        require(name.endswith(".tar"), "Unsupported package compression")
        result = raw
    require(len(result) <= TAR_CAP, "Package decompression limit")
    return result


def inert_tar(raw, expected):
    """Bounded framing before stdlib GNU name resolution; never extract files.

    Only one GNU long-name record immediately followed by a regular/directory
    header is supported. PAX, sparse, long-link, device and link records stop.
    The framing pass prevents recursive extension parsing and hidden trailers.
    """
    require(len(raw) <= TAR_CAP and len(raw) % 512 == 0)
    offset, count, pending = 0, 0, False
    while offset + 512 <= len(raw):
        header = raw[offset:offset + 512]
        if header == b"\0" * 512:
            require(not pending and len(raw) - offset >= 1024
                    and not raw[offset:].strip(b"\0"), "Invalid tar trailer")
            break
        count += 1
        require(count <= ENTRY_CAP, "Package entry limit")
        require(header[257:265] in (b"ustar\x0000", b"ustar  \x00"), "Unsupported tar format")
        for field in (header[100:108], header[108:116], header[116:124],
                      header[124:136], header[136:148], header[148:156],
                      header[329:337], header[337:345]):
            require(not field.strip(b"\0") or re.fullmatch(rb"[ 0-7]*\x00?[ ]*", field),
                    "Unsupported tar number")
        try:
            info = tarfile.TarInfo.frombuf(header, "ascii", "strict")
        except (tarfile.HeaderError, UnicodeError, ValueError) as exc:
            raise SDRejected("Invalid tar header") from exc
        require(info.type in (tarfile.REGTYPE, tarfile.AREGTYPE, tarfile.DIRTYPE,
                              tarfile.GNUTYPE_LONGNAME), "Unsafe package member type")
        require(info.uid == info.gid == info.devmajor == info.devminor == 0
                and not info.linkname, "Unsafe package ownership or link")
        size = info.size
        require(0 <= size <= MEMBER_CAP and offset + 512 + size <= len(raw), "Package member limit")
        start = offset + 512
        offset = start + ((size + 511) // 512) * 512
        require(offset <= len(raw) and not raw[start + size:offset].strip(b"\0"), "Invalid tar padding")
        if info.type == tarfile.GNUTYPE_LONGNAME:
            require(not pending and info.name == "././@LongLink" and 1 < size <= 4096
                    and info.mode == 0o644, "Invalid GNU name extension")
            value = raw[start:start + size]
            require(value.endswith(b"\0") and b"\0" not in value[:-1]
                    and value[:-1].isascii(), "Invalid GNU name")
            pending = True
        else:
            pending = False
    else:
        raise SDRejected("Missing tar trailer")
    directories = {""}
    for name in expected:
        directories.update(str(p) for p in Path(name).parents if str(p) != ".")
    seen, contents = set(), {}
    try:
        with tarfile.open(fileobj=io.BytesIO(raw), mode="r:", encoding="ascii", errors="strict") as archive:
            for info in archive:
                name = info.name
                if name.startswith("./"):
                    name = name[2:]
                if info.isdir() and name.endswith("/"):
                    name = name[:-1]
                require(name not in seen and (name == "" or not name.startswith("/")
                        and all(p not in ("", ".", "..") for p in name.split("/"))),
                        "Duplicate or unsafe package path")
                seen.add(name)
                if info.isdir():
                    require(name in directories and info.size == 0 and info.mode == 0o755,
                            "Unexpected package directory")
                else:
                    require(info.isreg() and name in expected, "Unexpected package member")
                    data = raw[info.offset_data:info.offset_data + info.size]
                    require(info.mode == expected[name]["mode"] and sha(data) == expected[name]["sha256"],
                            "Package inventory mismatch")
                    contents[name] = data
    except (tarfile.TarError, UnicodeError, ValueError) as exc:
        raise SDRejected("Invalid package tar") from exc
    require(set(contents) == set(expected), "Incomplete package inventory")
    return contents


def standard_tar(raw, expected):
    """Use Python's GNU/PAX support without extracting or executing anything."""
    require(len(raw) <= TAR_CAP, 'Expanded archive too large')
    result, seen = {}, set()
    directories = {'.'}
    for name in expected:
        directories.update(str(parent) for parent in Path(name).parents)
    with tarfile.open(fileobj=io.BytesIO(raw), mode='r:') as archive:
        for index, member in enumerate(archive):
            require(index < ENTRY_CAP and member.uid == member.gid == 0,
                    'Archive ownership/count rejected')
            require(member.uname in ('', 'root') and member.gname in ('', 'root')
                    and not member.sparse
                    and not set(member.pax_headers) - {'path', 'mtime', 'atime', 'ctime'},
                    'Unsupported archive extension metadata')
            name = member.name
            while name.startswith('./'):
                name = name[2:]
            name = name.rstrip('/') or '.'
            require(not Path(name).is_absolute() and '..' not in Path(name).parts
                    and name not in seen and not member.mode & 0o7022,
                    'Unsafe or duplicate archive path/mode')
            seen.add(name)
            if member.isdir():
                require(name in directories and member.mode == 0o755, 'Unexpected archive directory')
                continue
            require(member.type in (tarfile.REGTYPE, tarfile.AREGTYPE)
                    and name in expected and member.size <= MEMBER_CAP,
                    'Unexpected file/link/device in archive')
            require(member.mode == expected[name]['mode'], 'Archive mode differs')
            stream = archive.extractfile(member)
            require(stream is not None)
            with stream:
                value = stream.read(MEMBER_CAP + 1)
            require(len(value) == member.size and sha(value) == expected[name]['sha256'],
                    'Archive member checksum differs')
            result[name] = value
    require(set(result) == set(expected), 'Archive inventory differs')
    return result


def deb_members(raw):
    require(len(raw) <= ARCHIVE_CAP, 'Debian archive too large')
    require(raw[:8] == b"!<arch>\n", "Not a Debian archive")
    offset, members = 8, {}
    while offset < len(raw):
        require(len(members) < 3 and offset + 60 <= len(raw), "Unexpected ar member")
        header = raw[offset:offset + 60]
        require(header[58:] == b"`\n" and re.fullmatch(rb"[0-9]+ *", header[48:58]), "Invalid ar header")
        require(header[28:34].strip() == header[34:40].strip() == b"0"
                and header[40:48].strip() == b"100644", "Unsafe ar metadata")
        name = header[:16].decode("ascii").rstrip(" ")
        if name.endswith("/"):
            name = name[:-1]
        allowed = {"debian-binary", "control.tar", "control.tar.xz", "control.tar.gz",
                   "data.tar", "data.tar.xz", "data.tar.gz"}
        require(name in allowed and name not in members, "Unsafe or duplicate ar member")
        size = int(header[48:58])
        start = offset + 60
        require(size <= ARCHIVE_CAP and start + size <= len(raw))
        members[name] = raw[start:start + size]
        offset = start + size
        if size % 2:
            require(raw[offset:offset + 1] == b"\n", "Invalid ar padding")
            offset += 1
    require(list(members)[0:1] == ["debian-binary"] and members["debian-binary"] == b"2.0\n"
            and len(members) == 3, "Invalid Debian members")
    control = [n for n in members if n.startswith("control.tar")]
    data = [n for n in members if n.startswith("data.tar")]
    require(len(control) == len(data) == 1 and list(members) == ["debian-binary", control[0], data[0]])
    return members, control[0], data[0]


def inspect_archive(raw, product, release, *, standard=False):
    """Data-only ar/tar verification of selected bytes against installed trust."""
    require(len(raw) <= ARCHIVE_CAP and len(raw) == release["size"]
            and sha(raw) == release["sha256"] and release_identity(release) == product.release_identity,
            "Archive identity mismatch")
    return _inspect_contents(raw, product, release, standard, 'python3, openssh-client')


def _inspect_contents(raw, product, release, standard, dependencies):
    members, control, data = deb_members(raw)
    control_raw = unpack_inert(members[control], control)
    # Discover only the control file's hash; structural inspection still admits
    # precisely one regular member. Scripts, md5sums, hooks and triggers stop.
    require(len(control_raw) <= 1024 * 1024, "Oversized Debian control")
    header = control_raw[:512]
    require(len(header) == 512)
    # dpkg-deb emits a root directory before control. Locate by a bounded strict
    # prepass; final inert_tar verifies every header, name, mode and trailer.
    pos, controls = 0, []
    while pos + 512 <= len(control_raw) and control_raw[pos:pos + 512] != b"\0" * 512:
        h = control_raw[pos:pos + 512]
        require(re.fullmatch(rb"[ 0-7]*\x00?[ ]*", h[124:136]) is not None)
        size = int(h[124:136].strip(b" \0") or b"0", 8)
        require(size <= 65536 and pos + 512 + size <= len(control_raw))
        if h[156:157] in (b"0", b"\0"):
            controls.append(control_raw[pos + 512:pos + 512 + size])
        pos += 512 + ((size + 511) // 512) * 512
    require(len(controls) == 1)
    control_bytes = (standard_tar if standard else inert_tar)(
        control_raw, {"control": {"sha256": sha(controls[0]), "mode": 0o644}})["control"]
    fields = {}
    previous = None
    for line in control_bytes.decode("utf-8").splitlines():
        if line.startswith(" "):
            require(previous == "Description", "Unsupported control continuation")
            continue
        require(": " in line and not line[0].isspace(), "Unsupported control field")
        key, value = line.split(": ", 1)
        require(key not in fields and key in {"Package", "Version", "Architecture", "Maintainer",
                "Description", "Section", "Priority", "Installed-Size", "Depends"}, "Unexpected control field")
        fields[key] = value
        previous = key
    require(all(fields.get(k) == release[v] for k, v in
                (("Package", "product"), ("Version", "version"), ("Architecture", "architecture"))),
            "Wrong Debian control identity")
    if standard:
        require(fields.get('Depends') == dependencies, 'Unexpected package dependencies')
    expected = {"usr/lib/cloudstick-installer/" + n: r for n, r in product.files.items()}
    expected["usr/lib/cloudstick-installer/setup/sd-admission.json"] = {
        "sha256": sha(product.admission_bytes), "mode": 0o644}
    expected.update(product.external_files)
    contents = (standard_tar if standard else inert_tar)(unpack_inert(members[data], data), expected)
    return {name: contents[name] for name in product.external_files}


def helper_artifact(path, release, product):
    """Admit an exact newer helper against the installed laptop file inventory.

    This cannot extend or replace the immutable candidate3 core admission.
    The native package manager performs the helper upgrade only after core
    commissioning; the laptop never executes target installation code.
    """
    require(type(path) is str and Path(path).is_absolute())
    release_identity(release)
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                and info.st_size == release['size'] <= ARCHIVE_CAP, 'Unsafe helper archive')
        raw = stream.read(ARCHIVE_CAP + 1)
        inspect_archive(raw, product, release, standard=True)
        now = os.fstat(stream.fileno())
        require((info.st_dev, info.st_ino, info.st_size, info.st_ctime_ns) ==
                (now.st_dev, now.st_ino, now.st_size, now.st_ctime_ns), 'Helper archive changed')
    return raw


def helper_product(raw, release):
    """Reconstruct data-only inventory from the approved root-owned staging record."""
    from types import SimpleNamespace
    admission = json.loads(raw)
    require(type(admission) is dict and set(admission) == {'schema', 'identity', 'files', 'external_files'}
            and type(admission['schema']) is int and admission['schema'] == 2
            and admission['identity'] == release_identity(release))
    files, external = admission['files'], admission['external_files']
    require(type(files) is dict and 50 <= len(files) <= 1024
            and type(external) is dict and 1 <= len(external) <= 128)
    for name, record in files.items():
        inventory_record(name, record)
        require(name != 'setup/sd-admission.json')
    for name, record in external.items():
        inventory_record(name, record)
        require(not name.startswith('usr/lib/cloudstick-installer/'))
    require(set(external) == {n for n in CANDIDATE3_FILES if not n.startswith('usr/lib/cloudstick-installer/')},
            'Unexpected helper system files')
    # Helper compatibility never admits changed or additional original payloads.
    original = {n.removeprefix('usr/lib/cloudstick-installer/'): r for n, r in CANDIDATE3_FILES.items()
                if n.startswith('usr/lib/cloudstick-installer/payload/')}
    require({n: r for n, r in files.items() if n.startswith('payload/')} == original,
            'Helper changes original payload')
    return SimpleNamespace(release_identity=admission['identity'], files=files,
                           external_files=external, admission_bytes=raw)


def verify_artifact(path, release, product=None):
    """Pinned byte verification only. The retired ar/tar parser is never called."""
    pinned_release(release)
    require(type(path) is str and Path(path).is_absolute())
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size == release["size"])
        raw = stream.read(release["size"] + 1)
        require(len(raw) == release["size"] and sha(raw) == release["sha256"], "Pi core bytes changed")
        now = os.fstat(stream.fileno())
        require((info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns) ==
                (now.st_dev, now.st_ino, now.st_size, now.st_mtime_ns, now.st_ctime_ns))
    return raw


def bootstrap_inventory(raw):
    value = json.loads(raw)
    require(type(value) is dict and set(value) == {"schema", "files"} and value["schema"] == 1)
    require(type(value["files"]) is dict and set(value["files"]) == set(BOOTSTRAP_FILES))
    for name, record in value["files"].items():
        inventory_record(name, record)
        require(record["mode"] == 0o644)
    return value


def bootstrap_bytes(product):
    # This file must itself belong to the protected laptop product inventory.
    admission = bootstrap_inventory(product.read("setup/sd-bootstrap-admission.json"))
    result = {}
    for name, record in admission["files"].items():
        raw = product.read("setup/" + name)
        require(sha(raw) == record["sha256"], "Bootstrap differs from protected admission")
        result[name] = raw
    return admission, result


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def provision():
    return runpy.run_path(str(BASE / "provision.py"))


def credential_hashes(username, password, maintenance_password):
    """Pure, salted existing semantics. Never retain or return plaintext."""
    require(all(type(x) is str for x in (username, password, maintenance_password)))
    web, maintenance = provision()["credentials"](username, password, maintenance_password)
    return {"web": web, "maintenance": maintenance}


def validate_hashes(value):
    require(type(value) is dict and set(value) == {"web", "maintenance"})
    web, maint = value["web"], value["maintenance"]
    require(type(web) is dict and set(web) == {"username", "salt", "iterations", "password_hash"})
    require(type(maint) is dict and set(maint) == {"salt", "hash"})
    require(type(web["username"]) is str and re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", web["username"]))
    require(type(web["iterations"]) is int and web["iterations"] == 600000)
    require(all(type(x) is str and re.fullmatch(r"[a-f0-9]{64}", x)
                for x in (web["salt"], web["password_hash"], maint["salt"], maint["hash"])))
    require(web["salt"] != maint["salt"] and web["password_hash"] != maint["hash"])
    return value


def capacity_bytes(settings):
    size = settings.get("capacity_gib", 16)
    require(type(size) is int and size in (8, 16, 24, 32), "Unsupported USB capacity")
    return size * 1024**3


def settings_value(value):
    keys = {"release_sha256", "shared_folder", "enable_filen", "enable_tailscale",
            "filen_destination", "operating_mode"}
    require(type(value) is dict and keys <= value.keys()
            and not value.keys() - keys - {"verification_method", "capacity_gib", "device_label"})
    require(type(value["release_sha256"]) is str and re.fullmatch(r"[a-f0-9]{64}", value["release_sha256"]))
    folder = value["shared_folder"]
    require(type(folder) is str and re.fullmatch(r"[A-Za-z0-9_-]{1,64}", folder)
            and folder.upper() not in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1,10)), *(f"LPT{i}" for i in range(1,10))})
    require(type(value["enable_filen"]) is bool and type(value["enable_tailscale"]) is bool)
    destination = value["filen_destination"]
    require(type(destination) is str and ((value["enable_filen"] and re.fullmatch(
            r"/[A-Za-z0-9_-]{1,64}(?:/[A-Za-z0-9_-]{1,64}){0,7}", destination))
            or (not value["enable_filen"] and destination == "")))
    require(value["operating_mode"] == "preserve")
    require(value.get("verification_method", "sha256") in ("sha256", "publisher-signature"))
    if capacity_bytes(value) != CAPACITY:
        require(value["release_sha256"] == FRESH_RELEASE["sha256"], "Legacy package requires 16 GiB")
        keys.add("capacity_gib")
    require(type(value.get("device_label", "")) is str and re.fullmatch(r"[A-Za-z0-9 _.-]{0,64}", value.get("device_label", "")))
    return {**{k: value[k] for k in keys}, "verification_method": value.get("verification_method", "sha256")}


class Product:
    """Read exact admitted installed bytes. Constructible for disposable unit tests.

    No production entry point accepts a product root or inventory from a caller.
    Admission file itself is excluded from its file hashes to avoid self-reference.
    """
    def __init__(self, tree):
        self.base = Path(tree.path)
        self.tree = tree
        try:
            self.admission_bytes, admission_info = self.tree.read("setup/sd-admission.json")
            require(stat.S_IMODE(admission_info.st_mode) == 0o644)
            self.admission = json.loads(self.admission_bytes)
            require(set(self.admission) == {"schema", "identity", "files", "external_files"}
                    and type(self.admission["schema"]) is int and self.admission["schema"] == 2)
            self.release_identity = self.admission["identity"]
            require(type(self.release_identity) is dict and set(self.release_identity) == IDENTITY_KEYS)
            # Reuse canonical manifest validation without embedding an archive
            # identity. These synthetic fields validate identity syntax only.
            require(release_identity({**self.release_identity, "sha256": "0" * 64, "size": 1,
                    "filename": "cloudstick-installer_" + self.release_identity["version"] + "_all.deb"})
                    == self.release_identity)
            self.external_files = self.admission["external_files"]
            require(type(self.external_files) is dict and 1 <= len(self.external_files) <= 128)
            for name, record in self.external_files.items():
                inventory_record(name, record)
                require(not name.startswith("usr/lib/cloudstick-installer/")
                        and name != "usr/lib/cloudstick-installer")
            self.files = self.admission["files"]
            require(type(self.files) is dict and 50 <= len(self.files) <= 1024)
            actual = set()
            for directory, dirs, files in os.walk(self.base, followlinks=False):
                for name in dirs:
                    info = (Path(directory) / name).lstat()
                    require(stat.S_ISDIR(info.st_mode) and info.st_uid == self.tree.owner
                            and not info.st_mode & 0o022, "Unsafe product directory")
                for name in files:
                    actual.add((Path(directory) / name).relative_to(self.base).as_posix())
            require(actual == set(self.files) | {"setup/sd-admission.json"}, "Exact product inventory differs")
            for name, record in self.files.items():
                inventory_record(name, record)
                require(name != "setup/sd-admission.json")
                self.read(name)
            require({"provision.py", "install.py", "manifest.json", "setup/sd_target.py",
                     "setup/sd_install.py", "setup/sd_firstboot.py", "setup/unified_install.py",
                     "setup/privileged_helper.py"} <= self.files.keys())
            self.manifest = json.loads(self.read("manifest.json"))
            require(type(self.manifest) is dict and len(self.manifest) == 47)
            require({n for n in self.files if n.startswith("payload/")} ==
                    {"payload/" + n for n in self.manifest})
            for name, record in self.manifest.items():
                require(record == self.files["payload/" + name], "Payload admission differs")
            self.identity = digest(self.admission)
        except BaseException:
            self.tree.close()
            raise

    def read(self, name):
        raw, info = self.tree.read(name, 16 * 1024 * 1024)
        require(sha(raw) == self.files[name]["sha256"]
                and stat.S_IMODE(info.st_mode) == self.files[name]["mode"], "Trusted product changed")
        return raw

    def close(self):
        self.tree.close()


def production_product():
    # Read-only planning may use the installed trust record, never workspace data.
    require(BASE == APP, "Installed product admission unavailable")
    from privileged_helper import verify_trusted_tree
    verify_trusted_tree()
    return Product(Tree(str(APP), lambda: None, owner=0))


def authority():
    require(os.geteuid() == 0 and sys.flags.isolated == 1 and BASE == APP,
            "Isolated installed administrator helper required")
    from privileged_helper import verify_trusted_tree
    verify_trusted_tree()


def records(raw, fields):
    require(b"\0" not in raw and raw.endswith(b"\n"), "Malformed account database")
    result = {}
    for line in raw.decode("utf-8").splitlines():
        parts = line.split(":")
        require(len(parts) == fields and parts[0] and parts[0] not in result,
                "Malformed account database")
        result[parts[0]] = parts
    return result


def missing_packages(raw):
    installed = set()
    for paragraph in raw.decode("utf-8").split("\n\n"):
        fields = {}
        for line in paragraph.splitlines():
            if line and not line[0].isspace() and ": " in line:
                key, value = line.split(": ", 1)
                require(key not in fields, "Ambiguous package status")
                fields[key] = value
        if (fields.get("Status") == "install ok installed"
                and fields.get("Architecture") in ("arm64", "all")):
            installed.add(fields.get("Package"))
    return sorted(set(REQUIRED_PACKAGES) - installed)


def apt_trust(root):
    """Only existing supported OS sources; no credentials/hooks/custom repositories.

    Bind OS keyring bytes to the reviewed card plan. This preserves the selected
    OS's trust; it does not independently authenticate the initial OS installation.
    Completion copies these two sources into private apt state with hooks disabled.
    """
    hashes = {}
    for name, (uris, legacy_keyring) in APT_SOURCES.items():
        admitted_keyrings = {legacy_keyring, legacy_keyring.removesuffix(".gpg") + ".pgp"}
        raw = root.read(name, 65536)[0]
        hashes[name] = sha(raw)
        require(b"\0" not in raw)
        for paragraph in raw.decode("ascii").strip().split("\n\n"):
            fields = {}
            for line in paragraph.splitlines():
                if not line or line.startswith("#"):
                    continue
                require(": " in line and not line[0].isspace(), "Unsupported package source")
                key, value = line.split(": ", 1)
                require(key not in fields)
                fields[key] = value
            if not fields:
                continue
            require({"Types", "URIs", "Suites", "Components", "Signed-By"} <= fields.keys()
                    and not fields.keys() - {"Types", "URIs", "Suites", "Components", "Signed-By", "Architectures"})
            require(fields["Types"] in ("deb", "deb deb-src")
                    and set(x.rstrip("/") for x in fields["URIs"].split()) <= uris
                    and bool(fields["URIs"].split())
                    and set(fields["Suites"].split()) <= {"trixie", "trixie-updates", "trixie-security"}
                    and bool(fields["Suites"].split())
                    and set(fields["Components"].split()) <= {"main", "contrib", "non-free", "non-free-firmware"}
                    and "main" in fields["Components"].split()
                    and fields["Signed-By"] in admitted_keyrings
                    and fields.get("Architectures", "arm64") == "arm64", "Unapproved package source")
            keyring = fields["Signed-By"].lstrip("/")
            hashes[keyring] = sha(root.read(keyring, 1024 * 1024)[0])
    return hashes


def dpkg_trust(root):
    """Bind all dpkg configuration, admitting only reviewed non-executable flags.

    Unknown directives (including invoke hooks, includes, force overrides and
    path filters) require review. No target configuration is executed to parse it.
    """
    hashes = {}
    names = ["etc/dpkg/dpkg.cfg"]
    try:
        parent, leaf = root.parent("etc/dpkg/dpkg.cfg.d/unused")
    except (FileNotFoundError, SDRejected):
        root.absent("etc/dpkg/dpkg.cfg.d")
    else:
        try:
            entries = sorted(os.listdir(parent))
            require(len(entries) <= 128, "Too many dpkg configuration files")
            names.extend("etc/dpkg/dpkg.cfg.d/" + n for n in entries)
        finally:
            os.close(parent)
    for name in names:
        try:
            raw = root.read(name, 65536)[0]
        except (FileNotFoundError, SDRejected):
            root.absent(name)
            hashes[name] = None
            continue
        require(b"\0" not in raw)
        for line in raw.decode("ascii").splitlines():
            option = line.split("#", 1)[0].strip()
            require(option in ("", "no-debsig", "log /var/log/dpkg.log"),
                    "Unreviewed dpkg configuration directive")
            if option == "log /var/log/dpkg.log":
                # Standard Debian logging is data output, not an executable hook.
                # Inspect metadata only; never read the target's log contents.
                try:
                    parent, leaf = root.parent("var/log/dpkg.log")
                except FileNotFoundError:
                    root.absent("var/log/dpkg.log")
                else:
                    try:
                        try:
                            info = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
                        except FileNotFoundError:
                            info = None
                        if info is not None:
                            require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                                    and info.st_dev == root.identity[0]
                                    and info.st_uid == root.owner and not info.st_mode & 0o022,
                                    "Unsafe standard dpkg log destination")
                    finally:
                        os.close(parent)
        hashes[name] = sha(raw)
    return hashes


def native_trigger_inventory(root):
    result = {}
    for directory in ("var/lib/dpkg/triggers", "etc/apt/apt.conf.d"):
        try:
            parent, _ = root.parent(directory + "/unused")
        except (FileNotFoundError, SDRejected):
            root.absent(directory)
            result[directory] = None
            continue
        try:
            names = sorted(os.listdir(parent))
            require(len(names) <= 256)
            for name in names:
                if directory.endswith("triggers") and name == "Lock":
                    continue
                raw, info = root.read(directory + "/" + name)
                result[directory + "/" + name] = {"sha256": sha(raw), "mode": stat.S_IMODE(info.st_mode)}
        finally:
            os.close(parent)
    return result


# Fixed candidate3 provisioning destinations, independent of an installed module.
NATIVE_NEW_PATHS = frozenset({
    'opt/cloudstick',
    'opt/cloudstick-guardian',
    'opt/cloudstick-storage',
    'opt/cloudstick-maintenance',
    'usr/local/lib/cloudstick',
    'home/pi/cloudstick-direct-v2',
    'etc/cloudstick-auth',
    'var/cloudstick',
    'var/lib/cloudstick-storage',
    'var/lib/cloudstick-storage/operations',
    'var/backups/cloudstick',
    'var/backups/cloudstick/verified-backups',
    'var/lib/cloudstick-desktop',
    'var/lib/cloudstick-maintenance',
    'var/lib/cloudstick-guardian',
    'var/lib/cloudstick-public-status',
    FIRSTBOOT_STATUS,
    'mnt/cloudstick_ro',
    'var/lib/cloudstick-public-probe',
    'piusb.img',
    'etc/cloudstick-auth/credentials.json',
    'opt/cloudstick-maintenance/auth.json',
    'opt/cloudstick-storage/backup_registry.json',
    'var/cloudstick/software-install.lock',
    'etc/systemd/system/cloudstick.service',
    'var/lib/cloudstick-provision',
})


def native_prerequisites(root):
    missing = set(missing_packages(root.read("var/lib/dpkg/status", 32 * 1024**2)[0]))
    required = sorted(missing & {"python3", "openssh-client"})
    require(not required, "Candidate3 prerequisite not configured: " + ", ".join(required))


USB_WATCH = "cloudstick-usb-watch.service"
USB_LIB = "usr/local/lib/cloudstick-usb"
USB_UNIT = "etc/systemd/system/" + USB_WATCH
USB_FILES = {"usb-recovery/usb_watch.py": USB_LIB + "/usb_watch.py",
             "usb-recovery/" + USB_WATCH: USB_UNIT}


def check_usb_destinations(root):
    for name in (USB_LIB, USB_UNIT, USB_UNIT + ".d",
                 "etc/systemd/system/multi-user.target.wants/" + USB_WATCH):
        root.absent(name)


# Exact Preview 42.5 desktop assets only. No user data, overrides or aliases.
OBSERVER_FILES = {'cloudstick-observe.service': '710bd900ae73dca202e3b3590d350bace15704f778645998d439c73a4a9ee4c0', 'cloudstick-observe.timer': 'e6bfbe2134678177bde5c1eea77c616282cc1ff18e910cf7c56b408700540920'}


def check_namespace(root, directory, parent, allowed):
    names = {name for name in os.listdir(parent) if "cloudstick" in name.lower()
             and directory + "/" + name not in allowed}
    if not names:
        return
    require(directory == "usr/lib/systemd/system" and names == set(OBSERVER_FILES),
            "Existing CloudStick state")
    for name, expected in OBSERVER_FILES.items():
        raw, info = root.read(directory + "/" + name, 4096)
        require(info.st_gid == root.owner and stat.S_IMODE(info.st_mode) == 0o644
                and sha(raw) == expected, "Untrusted CloudStick observer")


def native_fresh_readiness(root, plan):
    """Full collision/space gate before claim; caller authenticates staging first."""
    if plan.get("release") == FRESH_RELEASE:
        check_usb_destinations(root)
    reuse = inert_installer(root)
    require(reuse == plan["snapshot"]["inert_installer"], "Candidate3 state changed")
    prefix = "usr/lib/cloudstick-installer/payload/"
    destinations = {name[len(prefix):] for name in (fresh_inventory() if plan.get('release') == FRESH_RELEASE else CANDIDATE3_FILES) if name.startswith(prefix)}
    forbidden = destinations | NATIVE_NEW_PATHS | {
        "opt/cloudstick-filen", "home/pi/cloudstick-filen",
        "var/lib/cs-direct-installer-state", "var/lib/cloudstick-installer-state"}
    for name in sorted(forbidden):
        root.absent(name)
    # Only these exact authenticated preparation/package namespaces are exempt.
    allowed = {STATE, BOOTSTRAP, UNIT_PATH, LINK_PATH}
    if reuse is not None:
        allowed.add("usr/lib/cloudstick-installer")
    directories = ["opt", "etc", "var/lib", "var/backups", "etc/systemd/system",
                   "usr/lib/systemd/system", "etc/systemd/system/multi-user.target.wants",
                   "usr/lib"]
    # Pi OS normally merges /lib into /usr/lib. Inspect the link itself; never
    # follow an arbitrary alias, and cover non-merged layouts as candidate3 does.
    try:
        info = os.stat("lib", dir_fd=root.fd, follow_symlinks=False)
    except FileNotFoundError:
        pass
    else:
        if stat.S_ISLNK(info.st_mode):
            require(os.readlink("lib", dir_fd=root.fd) in ("usr/lib", "/usr/lib"),
                    "Unreviewed system library alias")
        else:
            directories.append("lib/systemd/system")
    for directory in directories:
        try:
            parent, _ = root.parent(directory + "/unused")
        except (FileNotFoundError, SDRejected):
            root.absent(directory)
            continue
        try:
            check_namespace(root, directory, parent, allowed)
        finally:
            os.close(parent)
    packages = root.read("var/lib/dpkg/status", 32 * 1024**2)[0]
    tailscale_fresh(root, packages)
    for name in ACCOUNT_FILES:
        root.absent("etc/" + name + ".cloudstick-original")
        root.absent("etc/" + name + ".cloudstick-new")
    space = os.fstatvfs(root.fd)
    require(space.f_bavail * space.f_frsize >= capacity_bytes(plan.get("settings", {})) + RESERVE,
            "Insufficient target image space and reserve")


def native_package_guard(root):
    """No pending dpkg transactions or triggers, and no apt executable config."""
    root.absent("root/.dpkg.cfg")
    native_prerequisites(root)
    status = root.read("var/lib/dpkg/status", 32 * 1024**2)[0]
    for paragraph in status.decode().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in paragraph.splitlines()
                      if line and not line[0].isspace() and ": " in line)
        if "Status" in fields:
            require(fields["Status"] in ("install ok installed", "deinstall ok config-files", "purge ok not-installed"),
                    "Pending package work requires review")
        require(not any(k.startswith("Triggers-") for k in fields), "Pending package triggers")
    for directory in ("var/lib/dpkg/updates",):
        try:
            parent, _ = root.parent(directory + "/unused")
        except (FileNotFoundError, SDRejected):
            root.absent(directory)
        else:
            try:
                require(not os.listdir(parent), "Pending dpkg updates")
            finally:
                os.close(parent)
    try:
        raw = root.read("var/lib/dpkg/triggers/Unincorp")[0]
    except (FileNotFoundError, SDRejected):
        root.absent("var/lib/dpkg/triggers/Unincorp")
    else:
        require(not raw.strip(), "Pending unincorporated triggers")
    for name in ("etc/apt/apt.conf",):
        try:
            raw = root.read(name)[0]
        except (FileNotFoundError, SDRejected):
            root.absent(name)
        else:
            require(not raw.strip(), "Unreviewed apt main configuration")
    return dpkg_trust(root)


def package_records(root, expected_files):
    """Admit only inert package records and the exact paths dpkg may replace.

    A forged old .list could otherwise cause upgrade cleanup outside the product.
    Maintainer hooks, triggers, conffiles and foreign multiarch records stop.
    """
    parent, _ = root.parent('var/lib/dpkg/info/unused')
    try:
        names = {n for n in os.listdir(parent) if n.startswith(('cloudstick-installer.', 'cloudstick-installer:'))}
    finally:
        os.close(parent)
    require('cloudstick-installer.list' in names
            and names <= {'cloudstick-installer.list', 'cloudstick-installer.md5sums'},
            'Unexpected installed package hook or record')
    expected = set(expected_files)
    directories = {str(p) for n in expected for p in Path(n).parents if str(p) != '.'}
    wanted = {'/.'} | {'/' + n for n in expected | directories}
    raw, info = root.read('var/lib/dpkg/info/cloudstick-installer.list')
    require(stat.S_IMODE(info.st_mode) == 0o644 and b'\0' not in raw)
    lines = raw.decode('utf-8').splitlines()
    require(len(lines) == len(wanted) and set(lines) == wanted, 'Installed package path list differs')
    if 'cloudstick-installer.md5sums' in names:
        raw, info = root.read('var/lib/dpkg/info/cloudstick-installer.md5sums')
        require(stat.S_IMODE(info.st_mode) == 0o644)
        seen = set()
        for line in raw.decode('ascii').splitlines():
            require(re.fullmatch(r'[a-f0-9]{32}  [A-Za-z0-9_./+@~-]+', line), 'Invalid package checksum record')
            checksum, name = line.split('  ', 1)
            require(name in expected and name not in seen, 'Unknown package checksum path')
            seen.add(name)
            data = root.read(name, MEMBER_CAP)[0]
            require(hashlib.md5(data, usedforsecurity=False).hexdigest() == checksum,
                    'Installed package checksum record differs')
        require(seen == expected, 'Incomplete package checksum record')
    return True


def tailscale_fresh(root, packages):
    if "tailscale" not in missing_packages(packages):
        return
    for name in ("var/lib/tailscale", "etc/default/tailscaled", "etc/tailscale",
                 "usr/bin/tailscale", "usr/sbin/tailscaled"):
        root.absent(name)
    # Even config-files/removed/half-configured records protect prior state.
    require(not re.search(rb"(?m)^Package: tailscale$", packages), "Prior Tailscale package protected")


def offline_boot_config(original):
    """Append only a Zero2W-effective overlay, preserving other model sections.

    Explicit model-only filters cannot match Zero2W. Unknown/stacked filters,
    includes and any possibly effective prior dwc2/host setting require review.
    """
    require(type(original) is str and "\0" not in original)
    inactive_models = {"cm4", "cm5", "pi3", "pi3+", "pi4", "pi5", "pi400", "cm3", "cm3+"}
    section = "all"
    for line in original.splitlines():
        clean = line.split("#", 1)[0].strip()
        if clean.startswith("["):
            require(re.fullmatch(r"\[[A-Za-z0-9+]+\]", clean), "Unsupported boot filter")
            section = clean[1:-1]
            require(section in inactive_models | {"all", "none", "pi0", "pi0w", "pi02"},
                    "Unreviewed boot filter")
            continue
        require(not re.match(r"include\s+", clean), "Included boot configuration requires review")
        if section in inactive_models | {"none"}:
            continue
        require(not re.match(r"dtoverlay\s*=\s*dwc2(?:,|\s*$)", clean),
                "Effective dwc2 configuration requires review")
        require(not re.match(r"(?:otg_mode\s*=|arm_64bit\s*=\s*0\s*$)", clean),
                "Conflicting effective boot setting")
    return original + ("" if not original or original.endswith("\n") else "\n") + (
        "\n# CloudStick Direct USB gadget (Pi Zero 2 W)\n[pi02]\ndtoverlay=dwc2\n[all]\n")


def inert_installer(root, *, installed_release=None):
    """Exact known inert installation only. Preserve actual dpkg state verbatim."""
    try:
        root.absent("usr/lib/cloudstick-installer")
        for name in CANDIDATE3_FILES:
            root.absent(name)
        status = root.read("var/lib/dpkg/status", 32 * 1024**2)[0]
        require(not re.search(rb"(?m)^Package: cloudstick-installer$", status), "Partial/foreign package record")
        try:
            parent, _ = root.parent("var/lib/dpkg/info/unused")
        except (FileNotFoundError, SDRejected):
            root.absent("var/lib/dpkg/info")
        else:
            try:
                require(not any(n.startswith(("cloudstick-installer.", "cloudstick-installer:")) for n in os.listdir(parent)), "Retained package metadata")
            finally:
                os.close(parent)
        return None
    except SDRejected:
        pass
    # Only the post-dpkg check can request the fresh variant. Existing
    # installations continue to require the original byte-for-byte inventory.
    if installed_release is not None:
        pinned_release(installed_release)
    fresh = installed_release == FRESH_RELEASE
    inventory = fresh_inventory() if fresh else CANDIDATE3_FILES
    version = FRESH_RELEASE['version'] if fresh else '0.6.0+candidate3'
    prefix = "usr/lib/cloudstick-installer/"
    expected = {n[len(prefix):] for n in inventory if n.startswith(prefix)}
    directories = {""}
    for name in expected:
        directories.update(str(p) for p in Path(name).parents if str(p) != ".")
    parent, leaf = root.parent("usr/lib/cloudstick-installer/unused")
    try:
        def scan(fd, relative=""):
            root._directory(os.fstat(fd), prefix.rstrip("/"))
            names = os.listdir(fd)
            require(len(names) <= ENTRY_CAP)
            found = set()
            for name in names:
                path = relative + name
                info = os.stat(name, dir_fd=fd, follow_symlinks=False)
                if stat.S_ISDIR(info.st_mode):
                    require(path in directories and stat.S_IMODE(info.st_mode) == 0o755,
                            "Unknown inert installer directory")
                    child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                    try:
                        found.update(scan(child, path + "/"))
                    finally:
                        os.close(child)
                else:
                    require(path in expected, "Unknown inert installer file")
                    found.add(path)
            return found
        require(scan(parent) == expected, "Incomplete candidate3 installation")
    finally:
        os.close(parent)
    for name, record in inventory.items():
        raw, info = root.read(name, MEMBER_CAP)
        require(sha(raw) == record["sha256"] and stat.S_IMODE(info.st_mode) == record["mode"]
                and info.st_gid == 0, "Candidate3 bytes or metadata changed")
    status = root.read("var/lib/dpkg/status", 32 * 1024**2)[0]
    paragraphs = [p for p in status.decode("utf-8").split("\n\n")
                  if "Package: cloudstick-installer" in p.splitlines()]
    require(len(paragraphs) == 1 and all(field in paragraphs[0].splitlines() for field in
            ("Version: " + version, "Architecture: all", "Status: install ok installed")),
            "Candidate3 dpkg identity unavailable")
    return {"version": version, "inventory_digest": digest(inventory),
            "dpkg_records": "retained_without_modification"}


def fresh_paths(root, manifest):
    reuse = inert_installer(root)
    p = provision()
    root.absent("var/lib/cloudstick-repair-jobs")
    forbidden = set(manifest) | set(p["NEW_DIRS"]) | set(p["NEW_FILES"]) | {
        p["MARKER"], STATE, BOOTSTRAP, "usr/lib/cloudstick-installer", "opt/cloudstick-filen",
        "var/lib/cs-direct-installer-state", "var/lib/cloudstick-installer-state",
        "home/pi/cloudstick-filen",
        "etc/systemd/system/cloudstick-sd-finalize.service",
        "etc/systemd/system/multi-user.target.wants/cloudstick-sd-finalize.service"}
    if reuse is not None:
        forbidden.remove("usr/lib/cloudstick-installer")
    for name in sorted(forbidden):
        root.absent(name)
    # Enumerate names only at fixed application namespaces, never card contents.
    for name in ("opt", "etc", "var/lib", "var/backups", "etc/systemd/system",
                 "usr/lib/systemd/system"):
        try:
            parent, _ = root.parent(name + "/unused")
        except (FileNotFoundError, SDRejected):
            root.absent(name)
            continue
        try:
            check_namespace(root, name, parent, set())
        finally:
            os.close(parent)
    return reuse


def os_mount_bindings(root, boot, target):
    """Check OS root/boot references, not just adjacent partition numbers."""
    cmdline = boot.read("cmdline.txt", 65536)[0]
    tokens = cmdline.decode("ascii").split()
    root_tokens = [x[5:] for x in tokens if x.startswith("root=")]
    partition = target["binding"]["root"]["partition"]
    expected_root = {"PARTUUID=" + partition["partuuid"], "UUID=" + partition["uuid"]}
    require(len(root_tokens) == 1 and root_tokens[0] in expected_root, "Boot/root partition mismatch")
    fstab = root.read("etc/fstab", 65536)[0]
    rows = [line.split() for line in fstab.decode("ascii").splitlines()
            if line.strip() and not line.lstrip().startswith("#")]
    for key, mount, fs in (("root", "/", "ext4"), ("boot", "/boot/firmware", "vfat")):
        selected = [row for row in rows if len(row) >= 2 and row[1] == mount]
        p = target["binding"][key]["partition"]
        require(len(selected) == 1 and len(selected[0]) == 6 and selected[0][2] == fs
                and selected[0][0] in {"UUID=" + p["uuid"], "PARTUUID=" + p["partuuid"]},
                "OS filesystem mapping mismatch")
    return {"cmdline": sha(cmdline), "fstab": sha(fstab)}


def inspect_tree(root, boot, manifest, target, capacity=CAPACITY):
    native_package_guard(root)
    # Refuse working/source/state paths by names before reading any OS files.
    reuse = fresh_paths(root, manifest)
    osraw = root.os_release()
    osinfo = dict(line.split("=", 1) for line in osraw.decode().splitlines() if "=" in line)
    require(osinfo.get("VERSION_ID", "").strip('"') == "13"
            and osinfo.get("ID", "").strip('"') in ("debian", "raspbian"), "Unsupported target OS")
    elf = root.read("usr/bin/dpkg", 16 * 1024 * 1024)[0]
    require(elf[:6] == b"\x7fELF\x02\x01" and elf[18:20] == b"\xb7\x00", "Target is not aarch64")
    passwd = root.read("etc/passwd")[0]
    group = root.read("etc/group")[0]
    users, groups = records(passwd, 7), records(group, 4)
    require("pi" in users and users["pi"][2:4] == ["1000", "1000"]
            and users["pi"][5] == "/home/pi" and "pi" in groups and groups["pi"][2] == "1000"
            and sum(p[2] == "1000" for p in users.values()) == 1
            and sum(g[2] == "1000" for g in groups.values()) == 1, "Unsupported target account")
    require("cloudstick-maint" not in users and "cloudstick-maint" not in groups, "Existing maintenance account")
    mapping = os_mount_bindings(root, boot, target)
    config = boot.read("config.txt")[0]
    proposed = offline_boot_config(config.decode("utf-8")).encode("utf-8")
    for name in ("config.txt.cloudstick-original", "config.txt.cloudstick-new", "CloudStick-pairing.pub"):
        boot.absent(name)
    for name in ACCOUNT_FILES:
        root.absent("etc/" + name + ".cloudstick-original")
        root.absent("etc/" + name + ".cloudstick-new")
    packages = root.read("var/lib/dpkg/status", 32 * 1024 * 1024)[0]
    tailscale_fresh(root, packages)
    require(os.fstatvfs(root.fd).f_bavail * os.fstatvfs(root.fd).f_frsize >= capacity + RESERVE,
            "Insufficient target image space and reserve")
    return {"os": sha(osraw), "passwd": sha(passwd), "group": sha(group),
            "boot": sha(config), "boot_proposed": sha(proposed), "packages": sha(packages),
            "missing_packages": missing_packages(packages), "apt_trust": apt_trust(root),
            "dpkg_trust": native_package_guard(root), "trigger_trust": native_trigger_inventory(root),
            "inert_installer": reuse, **mapping}


def discover(provider=collect_metadata):
    cards = []
    for target in targets(provider()):
        # Public topology only. Protected OS/account eligibility is checked by
        # the explicit authenticated inspection action, never discovery.
        cards.append({"id": target["id"], "label": "Mounted SD candidate; inspection required",
                      "target": target})
    return {"status": "SD_CARDS_LISTED", "cards": cards, "installation_performed": False}


def inspect(request):
    authority()
    require(type(request) is dict and set(request) == {"target"})
    target = validate_target(request["target"], collect_metadata())
    root, boot = open_target(target)
    try:
        manifest = json.loads((BASE / "manifest.json").read_bytes())
        snapshot = inspect_tree(root, boot, manifest, target)
        return {"status": "SD_TARGET_READY", "target": target,
                "checks": [{"name": "offline_target", "ok": True,
                            "detail": "Supported mounted OS/accounts; Pi hardware remains unverified"}],
                "missing_packages": snapshot["missing_packages"],
                "message": "Eligible for a bound offline plan; this grants no write authority.",
                "installation_performed": False}
    except (OSError, ValueError, RuntimeError, UnicodeError):
        return {"status": "SD_TARGET_BLOCKED", "target": target,
                "checks": [{"name": "offline_target", "ok": False,
                            "detail": "Target metadata, existing state or safety check requires review"}],
                "missing_packages": [], "message": "Stop for review; no files changed.",
                "installation_performed": False}
    finally:
        root.close()
        boot.close()


def writes(product, helper=False):
    admission, _ = bootstrap_bytes(product)
    result = {"package": PACKAGE_PATH, "bootstrap": {BOOTSTRAP + "/" + n: r for n, r in admission["files"].items()},
            "bootstrap_admission": BOOTSTRAP + "/admission.json",
            "records": STATE, "firstboot_unit": UNIT_PATH, "firstboot_enable_link": LINK_PATH,
            "boot": ["config.txt", "config.txt.cloudstick-original", "config.txt.cloudstick-new"],
            "staging_only": True, "native_pending": PENDING}
    if helper:
        result.update(helper_package=STATE + '/manager-runtime.deb',
                      helper_admission=STATE + '/manager-admission.json',
                      helper_completion_receipt='var/lib/cloudstick-public-status/installation.json',
                      helper_native_action='Native dpkg upgrade to the admitted account runtime after core commissioning')
    return result


def make_plan(request, product, root, boot):
    fields = {"target", "settings", "release", "artifact", "credential_hashes", "first_boot_completion"}
    require(type(request) is dict and set(request) in (fields, fields | {'helper'}))
    require(request["first_boot_completion"] is True, "Explicit native preparation consent required")
    settings = settings_value(request["settings"])
    pinned_release(request["release"])
    require(settings["release_sha256"] == request["release"]["sha256"])
    verify_artifact(request["artifact"], request["release"])
    admission, _ = bootstrap_bytes(product)
    plan = {"schema": 2, "target": request["target"], "settings": settings,
            "release": request["release"], "product_digest": digest(admission),
            "snapshot": {**inspect_tree(root, boot, product.manifest, request["target"], capacity_bytes(settings)),
                         "artifact": request["artifact"]},
            "credential_hashes": validate_hashes(request["credential_hashes"]),
            "first_boot_completion": True, "writes": writes(product)}
    if request["release"] == FRESH_RELEASE:
        check_usb_destinations(root)
        require(USB_FILES.keys() <= product.files.keys(), "Fresh helper lacks USB recovery")
        for name in USB_FILES:
            product.read(name)
        require(plan["snapshot"]["inert_installer"] is None and "helper" in request,
                "Fresh core requires an empty installation and matching account software")
    if 'helper' in request:
        helper = request['helper']
        require(type(helper) is dict and set(helper) == {'artifact', 'release'})
        helper_artifact(helper['artifact'], helper['release'], product)
        require(helper['release']['version'] != '0.6.0+candidate3', 'New account runtime required')
        plan['schema'] = 3
        plan['helper'] = {**helper, 'admission_sha256': sha(product.admission_bytes)}
        plan['writes'] = writes(product, helper=True)
    plan["digest"] = digest(plan)
    core = "repaired fresh Pi core" if plan["release"] == FRESH_RELEASE else "exact candidate3 package"
    return {"status": "SD_PLAN_READY", "plan": plan,
            "summary": [f"Stage {core} and separately admitted native bootstrap",
                        "Stage preferences and salted credential hashes; preserve OS accounts and product files",
                        "Back up scoped boot configuration; arm one-use native Pi completion",
                        "USB image, accounts and application configuration remain pending native boot"]
                       + (["After core commissioning: native matching account-runtime upgrade and nonsecret completion receipt"]
                          if plan['schema']==3 else [])
                       + (["Install bounded website recovery, Wi-Fi discovery and USB recovery after safe eject"]
                          if plan["release"] == FRESH_RELEASE else []),
            "pending": PENDING, "message": "Review staging writes and consented native Pi effects.",
            "installation_performed": False}


def plan_request(request):
    authority()
    require(type(request) is dict and "target" in request)
    validate_target(request["target"], collect_metadata())
    product = production_product()
    root, boot = open_target(request["target"])
    try:
        return make_plan(request, product, root, boot)
    finally:
        product.close()
        root.close()
        boot.close()


def validate_plan(plan, product):
    require(type(plan) is dict and type(plan.get('schema')) is int
            and ((plan['schema'] == 2 and set(plan) == PLAN_KEYS)
                 or (plan['schema'] == 3 and set(plan) == PLAN_KEYS | {'helper'}))
            and plan["first_boot_completion"] is True, "Old/invalid plan rejected")
    require(plan["digest"] == digest({k: v for k, v in plan.items() if k != "digest"}), "Plan changed")
    pinned_release(plan["release"])
    admission, _ = bootstrap_bytes(product)
    require(plan["product_digest"] == digest(admission)
            and plan["writes"] == writes(product, helper=plan['schema'] == 3), "Bootstrap changed")
    require(settings_value(plan["settings"]) == plan["settings"]
            and plan["settings"]["release_sha256"] == plan["release"]["sha256"])
    if plan["release"] == FRESH_RELEASE:
        require(plan["schema"] == 3 and plan["snapshot"]["inert_installer"] is None,
                "Fresh core cannot replace an existing installation")
    validate_hashes(plan["credential_hashes"])
    if plan['schema'] == 3:
        helper = plan['helper']
        require(type(helper) is dict and set(helper) == {'artifact', 'release', 'admission_sha256'}
                and type(helper['artifact']) is str and Path(helper['artifact']).is_absolute()
                and type(helper['admission_sha256']) is str
                and re.fullmatch(r'[a-f0-9]{64}', helper['admission_sha256']))
        release_identity(helper['release'])
    require(type(plan["snapshot"]) is dict and type(plan["snapshot"].get("artifact")) is str
            and Path(plan["snapshot"]["artifact"]).is_absolute())


def journal(root, event, **fields):
    # Append-only exclusive checkpoints. Any preexisting claim blocks a new run.
    root.new(STATE + "/" + event + ".json", canonical({"state": event, **fields}), 0o600)


def verify_enable_link(root):
    parent, leaf = root.parent(LINK_PATH)
    try:
        info = os.stat(leaf, dir_fd=parent, follow_symlinks=False)
        require(stat.S_ISLNK(info.st_mode) and info.st_uid == root.owner
                and os.readlink(leaf, dir_fd=parent) == LINK_TARGET, "Unexpected finalize link")
    finally:
        os.close(parent)


def card_public_identity(root):
    # Optional public identity from the same protected mount as the verified
    # write. Never read the private key or put pairing data in the receipt.
    pairing = ""
    try:
        raw, _ = root.read("etc/ssh/ssh_host_ed25519_key.pub", 512)
        match = re.fullmatch(rb"ssh-ed25519 ([A-Za-z0-9+/]{68})(?: [ -~]+)?\n?", raw)
        if match:
            pairing = "ssh-ed25519 " + match[1].decode("ascii")
    except (OSError, SDRejected):
        pass
    return pairing


def card_network_name(root):
    """Address hint only. Login must still match the independently read key."""
    try:
        raw, _ = root.read("etc/hostname", 64)
    except (OSError, SDRejected):
        return ""
    if not re.fullmatch(rb"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\n?", raw):
        return ""
    return raw.decode("ascii").strip().lower() + ".local"


def apply_transaction(plan, product, root, boot):
    validate_plan(plan, product)
    package = verify_artifact(plan["snapshot"]["artifact"], plan["release"])
    helper = None
    if plan['schema'] == 3:
        require(plan['helper']['admission_sha256'] == sha(product.admission_bytes), 'Helper admission changed')
        helper = helper_artifact(plan['helper']['artifact'], plan['helper']['release'], product)
    admission, files = bootstrap_bytes(product)
    require(inspect_tree(root, boot, product.manifest, plan["target"], capacity_bytes(plan["settings"])) ==
            {k: v for k, v in plan["snapshot"].items() if k != "artifact"}, "Target changed")
    pairing = card_public_identity(root)
    hostname = card_network_name(root) if pairing else ""
    root.mkdir(STATE, 0o700)
    journal(root, "CLAIMED", plan_digest=plan["digest"])
    root.new(STATE + "/plan.json", canonical(plan), 0o400)
    try:
        root.new(PACKAGE_PATH, package, 0o400)
        require(sha(root.read(PACKAGE_PATH, plan["release"]["size"])[0]) == plan["release"]["sha256"])
        if helper is not None:
            root.new(STATE + '/manager-runtime.deb', helper, 0o400)
            root.new(STATE + '/manager-admission.json', product.admission_bytes, 0o400)
            require(sha(root.read(STATE + '/manager-runtime.deb', ARCHIVE_CAP)[0]) == plan['helper']['release']['sha256'])
            require(sha(root.read(STATE + '/manager-admission.json')[0]) == plan['helper']['admission_sha256'])
        root.mkdir(BOOTSTRAP, 0o755)
        for name, raw in files.items():
            root.new(BOOTSTRAP + "/" + name, raw, 0o644)
        root.new(BOOTSTRAP + "/admission.json", canonical(admission), 0o644)
        bootraw = boot.read("config.txt")[0]
        boot.replace_backed("config.txt", offline_boot_config(bootraw.decode()).encode(),
                            plan["snapshot"]["boot"], "config.txt.cloudstick-original")
        from sd_firstboot import UNIT
        root.new(UNIT_PATH, UNIT, 0o644)
        # Direct, fixed enable link avoids executing hostile offline systemctl configuration.
        parent, leaf = root.parent(LINK_PATH, create=True)
        try:
            root.check()
            os.symlink(LINK_TARGET, leaf, dir_fd=parent)
            os.fsync(parent)
        finally:
            os.close(parent)
        verify_enable_link(root)
        require(root.read(UNIT_PATH)[0] == UNIT)
        require(inert_installer(root) == plan["snapshot"]["inert_installer"])
        receipt = {"schema": 2, "phase": "prepared-offline", "plan_digest": plan["digest"],
                   "target_id": plan["target"]["id"], "product_digest": digest(admission),
                   "release": plan["release"], "offline_prepared": True, "boot_verified": False,
                   "commissioned": False, "account_cloud_pending": True}
        root.new(STATE + "/receipt.json", canonical(receipt), 0o400)
        journal(root, "OFFLINE_PREPARED", receipt_digest=digest(receipt))
        return {"pairing": pairing, "network_hint": hostname, "status": "SD_OFFLINE_PREPARED", "phase": "prepared-offline", "receipt": receipt,
                "completed": ["Pinned package and admitted bootstrap staged", "Hashed preferences saved",
                              "Backed-up boot delta and one-use native unit armed"],
                "pending": PENDING, "message": "Card prepared; installation pending on Pi",
                "installation_performed": False}
    except BaseException:
        with contextlib.suppress(OSError, RuntimeError):
            journal(root, "REVIEW_REQUIRED", plan_digest=plan["digest"])
        return {"status": "SD_REVIEW_REQUIRED", "receipt": {"plan_digest": plan["digest"],
                "offline_prepared": False, "effects_may_have_occurred": True}, "completed": [],
                "pending": PENDING, "message": "Preserve staged card for review; no automatic replay.",
                "installation_performed": None}


def apply_request(request):
    # Reject before metadata acquisition, archive reads or any target effect.
    authority()
    require(type(request) is dict and set(request) == {"plan", "approved", "confirm_target_id", "first_boot_completion"})
    require(request["approved"] is True and request["first_boot_completion"] is True)
    product = production_product()
    try:
        plan = request["plan"]
        validate_plan(plan, product)
        require(request["confirm_target_id"] == plan["target"]["id"])
        root, boot = open_target(plan["target"])
        try:
            previous_umask = os.umask(0o077)
            try:
                return apply_transaction(plan, product, root, boot)
            except (OSError, RuntimeError, ValueError, KeyboardInterrupt):
                return {"status": "SD_REVIEW_REQUIRED", "receipt": {"plan_digest": plan["digest"],
                        "offline_prepared": False, "effects_may_have_occurred": True},
                        "completed": [], "pending": PENDING,
                        "installation_performed": None,
                        "message": "Stop for review; no automatic replay or rollback."}
            finally:
                os.umask(previous_umask)
        finally:
            root.close()
            boot.close()
    finally:
        product.close()
