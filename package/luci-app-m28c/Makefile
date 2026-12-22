include $(TOPDIR)/rules.mk

LUCI_TITLE:=MangoPi M28C Chinese dashboard
LUCI_DEPENDS:=+luci-base +luci-mod-status +rpcd-mod-luci +jq
LUCI_PKGARCH:=all
# Keep the same assets as the live dashboard. Old csstidy cannot process
# modern container queries and CSS custom properties reliably.
LUCI_MINIFY_CSS:=0
LUCI_MINIFY_JS:=0

PKG_LICENSE:=MIT
PKG_MAINTAINER:=M28C firmware contributors
PKG_VERSION:=1.1.2
PKG_RELEASE:=1

include $(TOPDIR)/feeds/luci/luci.mk

# call BuildPackage - OpenWrt buildroot signature
