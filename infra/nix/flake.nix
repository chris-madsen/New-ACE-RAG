{
  description = "New ACE isolated development and build toolchain";
  inputs.nixpkgs.url = "github:NixOS/nixpkgs/2786a2a72088ecf32aea5b3ec52099e6a7cff78f";
  outputs = { nixpkgs, ... }: let
    system = "x86_64-linux";
    pkgs = import nixpkgs { inherit system; };
  in {
    devShells.${system}.default = pkgs.mkShell {
      packages = with pkgs; [ python314 uv nodejs_22 git curl jq kubernetes-helm kubectl buildkit runc skopeo ];
      LD_LIBRARY_PATH = "${pkgs.stdenv.cc.cc.lib}/lib";
      OPENSPEC_TELEMETRY = "0";
      OPENSPEC_NO_UPDATE_CHECK = "1";
      CODEGRAPH_TELEMETRY = "0";
    };
  };
}
