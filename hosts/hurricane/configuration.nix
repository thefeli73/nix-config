{
  lib,
  pkgs,
  ...
}: {
  imports = [
    ./hardware-configuration.nix
    ../../modules/common.nix
    ../../modules/desktops/hyprland-desktop.nix
    ../../modules/programs.nix
    ./vpn.nix
  ];
  # Extend home-manager configuration with host-specific monitor settings
  home-manager.users.schulze.imports = [
    ./hm/hyprland-monitors.nix
  ];

  networking.hostName = "hurricane";

  # Use the LUKS mapper to avoid a root mount timeout at the passphrase prompt.
  fileSystems."/".device = lib.mkForce "/dev/mapper/luks-5a27f03e-2d09-4590-9ba2-052059fc7e06";

  # Network security specific to host
  networking.firewall.allowedTCPPorts = [];
  networking.firewall.allowedUDPPorts = [];

  # Intel GPU support
  hardware.graphics = {
    enable = true;
    extraPackages = with pkgs; [
      vpl-gpu-rt # Intel GPU support

      intel-media-driver # LIBVA_DRIVER_NAME=iHD
      intel-vaapi-driver # LIBVA_DRIVER_NAME=i965 (older but works better for Firefox/Chromium)
      libvdpau-va-gl
    ];
  };

  # host-specific packages
  environment.systemPackages = with pkgs; [
    btop
  ];

  # Set a boot default without resetting manual choices on login.
  systemd.services.boot-power-profile = {
    description = "Set Power Saver at boot";
    wantedBy = ["graphical.target"];
    requires = ["power-profiles-daemon.service"];
    after = ["power-profiles-daemon.service"];
    before = ["display-manager.service"];
    serviceConfig = {
      Type = "oneshot";
      ExecStart = "${lib.getExe' pkgs.power-profiles-daemon "powerprofilesctl"} set power-saver";
      RemainAfterExit = true;
    };
  };

  # host-specific services
  services = {
    # Intel CPU overheating support
    thermald.enable = true;

    logind.settings.Login = {
      HandleLidSwitch = "suspend";
      HandleLidSwitchExternalPower = "suspend";
      HandleLidSwitchDocked = "suspend";
      LidSwitchIgnoreInhibited = true;
    };

    # Enable CUPS
    printing = {
      enable = true;
      drivers = [pkgs.hplip];
    };
    # Enable Avahi for mDNS automatic network discovery
    avahi = {
      enable = true;
      nssmdns4 = true;
      openFirewall = true;
    };
  };

  # This value determines the NixOS release from which the default
  # settings for stateful data, like file locations and database versions
  # on your system were taken. It‘s perfectly fine and recommended to leave
  # this value at the release version of the first install of this system.
  # Before changing this value read the documentation for this option
  # (e.g. man configuration.nix or on https://nixos.org/nixos/options.html).
  system.stateVersion = "25.05"; # Did you read the comment?
}
