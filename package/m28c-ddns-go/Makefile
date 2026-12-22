include $(TOPDIR)/rules.mk

PKG_NAME:=m28c-ddns-go
PKG_VERSION:=1.0.0
PKG_RELEASE:=1
PKG_LICENSE:=MIT

include $(INCLUDE_DIR)/package.mk

# The pinned ddns-go package ships only the binary and defines the service
# account. Its LuCI view additionally requires the ddns-go UCI namespace.
define Package/m28c-ddns-go
  SECTION:=net
  CATEGORY:=Network
  TITLE:=M28C UCI and procd integration for DDNS-Go
  DEPENDS:=+ddns-go +luci-app-ddns-go
  PKGARCH:=all
endef

define Package/m28c-ddns-go/conffiles
/etc/config/ddns-go
endef

define Build/Prepare
	$(INSTALL_DIR) $(PKG_BUILD_DIR)
endef

define Build/Configure
endef

define Build/Compile
endef

define Package/m28c-ddns-go/install
	$(INSTALL_DIR) $(1)/etc/config $(1)/etc/init.d $(1)/lib/upgrade/keep.d
	$(INSTALL_CONF) ./files/ddns-go.config $(1)/etc/config/ddns-go
	$(INSTALL_BIN) ./files/ddns-go.init $(1)/etc/init.d/ddns-go
	echo '/etc/ddns-go/' > $(1)/lib/upgrade/keep.d/m28c-ddns-go
endef

$(eval $(call BuildPackage,m28c-ddns-go))
