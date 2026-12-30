use std::{
    env, fs,
    path::{Path, PathBuf},
};

fn collect_art(dir: &Path, out: &mut Vec<PathBuf>) {
    println!("cargo:rerun-if-changed={}", dir.display());
    let Ok(entries) = fs::read_dir(dir) else {
        return;
    };
    let mut paths: Vec<PathBuf> = entries.flatten().map(|e| e.path()).collect();
    paths.sort();
    for path in paths {
        if path.is_dir() {
            collect_art(&path, out);
        } else if path
            .extension()
            .is_some_and(|x| x.eq_ignore_ascii_case("png") || x.eq_ignore_ascii_case("webp"))
        {
            println!("cargo:rerun-if-changed={}", path.display());
            let txt = path.with_extension("txt");
            if txt.exists() {
                println!("cargo:rerun-if-changed={}", txt.display());
            }
            out.push(path);
        }
    }
}

fn main() {
    let dir = PathBuf::from(env::var_os("CARGO_MANIFEST_DIR").unwrap()).join("../../assets/art");
    let mut files = Vec::new();
    collect_art(&dir, &mut files);
    files.sort();
    let mut table = String::from("&[\n");
    for path in files {
        let name = path
            .file_stem()
            .unwrap()
            .to_string_lossy()
            .to_ascii_lowercase();
        let meta = fs::read_to_string(path.with_extension("txt")).unwrap_or_default();
        table.push_str(&format!(
            "({name:?}, include_bytes!({path:?}), {meta:?}),\n"
        ));
    }
    table.push(']');
    fs::write(
        PathBuf::from(env::var_os("OUT_DIR").unwrap()).join("pictures.rs"),
        table,
    )
    .unwrap();
}
