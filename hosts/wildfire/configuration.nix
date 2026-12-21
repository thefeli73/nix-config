{
  lib,
  pkgs,
  ...
}: let
  scripts = import ../../modules/scripts {inherit pkgs;};
in {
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

  networking.hostName = "wildfire";

  # Use the LUKS mapper to avoid a root mount timeout at the passphrase prompt.
  fileSystems."/".device = lib.mkForce "/dev/mapper/luks-be9995ed-6b36-4f4d-a374-28a85fc50ed8";

  # AMD GPU support
  boot.initrd.kernelModules = ["amdgpu"]; # AMD GPU kernel module
  hardware.graphics.extraPackages = with pkgs; [
    rocmPackages.clr.icd # OpenCL
  ];

  networking.firewall = {
    allowedTCPPorts = [
      8081 # Expo
    ];

    interfaces.wg-felix.allowedTCPPorts = [
      4096 # OpenCode
    ];
  };

  # host-specific packages
  environment.systemPackages =
    (with pkgs; [
      lact
      #multiviewer-for-f1
      #wasabiwallet
      prismlauncher
      #davinci-resolve
      #ardour
      btop-rocm
    ])
    ++ [scripts.amdgpu-force-profile];

  security.sudo.extraRules = [
    {
      users = ["schulze"];
      commands = [
        {
          command = "/run/current-system/sw/bin/amdgpu-force-profile low";
          options = ["NOPASSWD"];
        }
        {
          command = "/run/current-system/sw/bin/amdgpu-force-profile auto";
          options = ["NOPASSWD"];
        }
      ];
    }
  ];

  services.udev.extraRules = ''
    # AURA LED controller, Blue Snowball and HyperX 7.1 Audio.
    ACTION=="add", SUBSYSTEM=="usb", ATTR{idVendor}=="0b05", ATTR{idProduct}=="19af", ATTR{power/control}="auto"
    ACTION=="add", SUBSYSTEM=="usb", ATTR{idVendor}=="0d8c", ATTR{idProduct}=="0005", ATTR{power/control}="auto"
    ACTION=="add", SUBSYSTEM=="usb", ATTR{idVendor}=="0951", ATTR{idProduct}=="16a4", ATTR{power/control}="auto"

    # Allow the RTL8852BE Wi-Fi adapter to suspend when idle.
    ACTION=="add", SUBSYSTEM=="pci", ATTR{vendor}=="0x10ec", ATTR{device}=="0xb852", ATTR{power/control}="auto"
  '';

  # This value determines the NixOS release from which the default
  # settings for stateful data, like file locations and database versions
  # on your system were taken. It‘s perfectly fine and recommended to leave
  # this value at the release version of the first install of this system.
  # Before changing this value read the documentation for this option
  # (e.g. man configuration.nix or on https://nixos.org/nixos/options.html).
  system.stateVersion = "23.11";
}
