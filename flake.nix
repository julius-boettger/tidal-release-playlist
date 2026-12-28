{
  inputs = {
    nixpkgs.url = "github:nixos/nixpkgs?ref=nixos-unstable";
    systems.url = "github:nix-systems/default"; # can run on all systems
  };

  outputs = { self, nixpkgs, systems, ... }:
  let
    eachSystem = fn: nixpkgs.lib.genAttrs (import systems) (system: fn system (import nixpkgs {
      inherit system;
    }));
  in
  {
    packages = eachSystem (system: pkgs: rec {
      default = tidal-release-playlist;
      tidal-release-playlist = with pkgs; python3Packages.buildPythonApplication rec {
        pname = "tidal-release-playlist";
        version = "0.1.0";
        pyproject = false;
      
        src = ./${pname}.py;
        dontUnpack = true;
      
        dependencies = with python3Packages; [
          tidalapi
          platformdirs
        ];
      
        installPhase = ''
          runHook preInstall
          install -Dm755 $src $out/bin/${pname}
          runHook postInstall
        '';
      };
    });

    devShells = eachSystem (system: pkgs: {
      default = pkgs.mkShell {
        packages = with pkgs; [
          (pkgs.python3.withPackages (pypkgs: with pypkgs; [
            tidalapi
            platformdirs
          ]))
        ];
      };
    });
  };
}
