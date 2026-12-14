{
  description = "New ACE isolated development and build toolchain";
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/2786a2a72088ecf32aea5b3ec52099e6a7cff78f";
  inputs.riftri-src = { url = "github:assistant-ui/riftri/e9530ec24dbc513d6c617af4935a6f8195d98213"; flake = false; };
  inputs.harbor-src = { url = "github:tenstorrent/harbor/33e3a17b639bdb9b34a07f6418a9fe3d68fe7887"; flake = false; };
  outputs = { nixpkgs, riftri-src, harbor-src, ... }: let
    system = "x86_64-linux";
    pkgs = import nixpkgs { inherit system; };
    pnpm = import ./pnpm.nix { inherit pkgs; };
    riftri = import ./riftri-source.nix { inherit pkgs riftri-src; };
    # Single locked package selection for the complete and lean CI shells.
    ciTools = with pkgs; [ python314 uv nodejs_24 git kubectl ] ++ [ pnpm ];
    ciShell = pkgs.mkShellNoCC {
      packages = ciTools;
      LD_LIBRARY_PATH = "${pkgs.stdenv.cc.cc.lib}/lib";
      ACE_HARBOR_TYPE_SOURCE = "${harbor-src}/src";
      ACE_HARBOR_TYPE_REVISION = harbor-src.rev;
    };
  in {
    packages.${system} = { ace-pnpm = pnpm; ace-riftri = riftri; ace-riftri-upstream = import ./riftri.nix { inherit pkgs; }; };
    # A generated receipt lets fast hosted CI use the identical versions
    # without fetching the Nix closure for every application-only PR.
    lib.toolchainVersions = {
      python = pkgs.python314.version;
      node = pkgs.nodejs_24.version;
      uv = pkgs.uv.version;
      pnpm = pnpm.version;
      nixpkgs = nixpkgs.rev;
    };
    devShells.${system} = {
      ci = ciShell;
      default = pkgs.mkShell {
        packages = ciTools ++ (with pkgs; [ curl jq kubernetes-helm buildkit runc skopeo osv-scanner yq-go ]) ++ [ riftri ];
        LD_LIBRARY_PATH = "${pkgs.stdenv.cc.cc.lib}/lib";
        ACE_HARBOR_TYPE_SOURCE = "${harbor-src}/src";
        ACE_HARBOR_TYPE_REVISION = harbor-src.rev;
        OPENSPEC_TELEMETRY = "0";
        OPENSPEC_NO_UPDATE_CHECK = "1";
        CODEGRAPH_TELEMETRY = "0";
      };
    };
  };
}
