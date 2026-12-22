"""Execute the public service defaults with mock OpenWrt interfaces."""

import json
import shutil
import subprocess
import unittest

from test_public_defaults import BASH, REPO


@unittest.skipUnless(BASH, "Shell tests need bash")
class M28CServices(unittest.TestCase):
    def ddns(self, options):
        init = (REPO / 'package/m28c-ddns-go/files/ddns-go.init').read_text(encoding='utf-8')
        mock = r'''
config_load() { test "$1" = ddns-go; }
config_get() { local k="UCI_$3"; printf -v "$1" %s "${!k:-$4}"; }
config_get_bool() { config_get "$@"; }
mkdir() { echo mkdir; }
chmod() { echo chmod; }
chown() { echo chown; }
procd_open_instance() { echo "instance=$1"; }
procd_set_param() { echo "$@"; }
procd_append_param() { echo "$@"; }
procd_close_instance() { :; }
procd_add_reload_trigger() { echo "reload=$1"; }
'''
        body = init + mock + options + '\nstart_service || exit 2\nservice_triggers\n'
        return subprocess.run([BASH, '-c', body], text=True, capture_output=True)

    def test_disabled_by_default_still_watches_uci(self):
        config = (REPO / 'package/m28c-ddns-go/files/ddns-go.config').read_text()
        self.assertIn("config ddns-go 'config'", config)
        self.assertIn("option enabled '0'", config)
        self.assertEqual("reload=ddns-go\n", self.ddns("").stdout)

    def test_enabled_uses_packaged_binary_and_luci_instance_name(self):
        result = self.ddns("UCI_enabled=1")
        self.assertEqual(0, result.returncode, result.stderr)
        self.assertIn("instance=ddns-go", result.stdout)
        self.assertIn("command /usr/bin/ddns-go -c /etc/ddns-go/config.yaml -l [::]:9876 -f 300", result.stdout)
        self.assertIn("user ddns-go", result.stdout)
        self.assertNotIn("-skipVerify", result.stdout)
        self.assertNotIn("/opt", result.stdout)
        custom = self.ddns("UCI_enabled=1 UCI_listen=127.0.0.1:8888 UCI_ttl=600 UCI_dns=192.0.2.1 UCI_noweb=1")
        self.assertIn("-l 127.0.0.1:8888 -f 600", custom.stdout)
        self.assertIn("command -dns 192.0.2.1", custom.stdout)
        self.assertIn("command -noweb", custom.stdout)
        self.assertNotEqual(0, self.ddns("UCI_enabled=1 UCI_ttl=0").returncode)

    @unittest.skipUnless(shutil.which('jq'), 'mock QModem response requires jq')
    def test_temperature_rpc_filters_payload_and_invalid_values(self):
        script = (REPO / 'package/luci-app-m28c/root/usr/libexec/rpcd/m28c').read_text(encoding='utf-8')
        script = script.replace('/sys/class/thermal/thermal_zone*', 'mock_zone')
        mock = r'''
cat() { echo soc-thermal; }
uci() {
    case "$*" in
        "-q -X show qmodem") echo "qmodem.test=modem-device" ;;
        "-q get qmodem.test.state") echo enabled ;;
        "-q get qmodem.test.at_port") echo /dev/null ;;
    esac
}
ubus() {
    [ "$*" = '-t 2 call qmodem base_info {"config_section":"test"}' ] || exit 1
    printf '{"modem_info":[{"key":"other","value":"hidden"},{"key":"temperature","value":"%s"}]}' "$READING"
}
'''
        script = script.replace('"$zone/temp"', '<<< "45555"')
        for value, expected in [('33°C', 33000), ('33.5 ℃', 33500), ('0', 0), ('-273', None), ('--', None)]:
            result = subprocess.run([BASH, '-c', 'READING=$3\n' + mock + script, 'rpc', 'call', 'temperatures', value],
                                    capture_output=True, check=True, text=True, encoding='utf-8')
            self.assertEqual({'cpu': 45555, 'modem': expected}, json.loads(result.stdout))
