/*
 * Tiny ELF entry point for the NetMod Linux AppImage.
 *
 * appimage-builder requires app_info.exec to be an ELF binary. All this does
 * is set up the AppImage environment and exec the bundled Python interpreter.
 */
#include <limits.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/stat.h>
#include <unistd.h>
#include <libgen.h>

static void prepend_env(const char *name, const char *value, int value_first) {
    const char *old = getenv(name);
    char buffer[16384];
    if (old && old[0]) {
        if (value_first)
            snprintf(buffer, sizeof(buffer), "%s:%s", value, old);
        else
            snprintf(buffer, sizeof(buffer), "%s:%s", old, value);
    } else {
        snprintf(buffer, sizeof(buffer), "%s", value);
    }
    setenv(name, buffer, 1);
}

static int is_dir(const char *path) {
    struct stat info;
    return stat(path, &info) == 0 && S_ISDIR(info.st_mode);
}

int main(int argc, char **argv) {
    char buffer[PATH_MAX];
    const char *appdir = getenv("APPDIR");

    if (!appdir || !is_dir(appdir)) {
        char exe_path[PATH_MAX];
        ssize_t length = readlink("/proc/self/exe", exe_path, sizeof(exe_path) - 1);
        if (length > 0) {
            exe_path[length] = '\0';
            char *bin_dir = dirname(strdup(exe_path));
            char *usr_dir = dirname(strdup(bin_dir));
            char *root_dir = dirname(strdup(usr_dir));
            setenv("APPDIR", root_dir, 1);
            appdir = getenv("APPDIR");
        }
    }
    if (!appdir) {
        fprintf(stderr, "netmod: APPDIR is not set\n");
        return 127;
    }

    snprintf(buffer, sizeof(buffer), "%s/usr/bin", appdir);
    prepend_env("PATH", buffer, 1);
    snprintf(buffer, sizeof(buffer), "%s/usr/share/netmod", appdir);
    prepend_env("PYTHONPATH", buffer, 0);
    snprintf(buffer, sizeof(buffer), "%s/usr/lib/python3/dist-packages", appdir);
    prepend_env("PYTHONPATH", buffer, 0);
    snprintf(buffer, sizeof(buffer), "%s/usr/lib:%s/usr/lib/x86_64-linux-gnu", appdir, appdir);
    prepend_env("LD_LIBRARY_PATH", buffer, 1);
    snprintf(buffer, sizeof(buffer), "%s/usr", appdir);
    setenv("PYTHONHOME", buffer, 1);
    snprintf(buffer, sizeof(buffer), "%s/usr/share", appdir);
    prepend_env("XDG_DATA_DIRS", buffer, 0);
    snprintf(buffer, sizeof(buffer), "%s/usr/share/netmod/resources", appdir);
    setenv("NETMOD_RESOURCE_DIR", buffer, 1);

    const char *plugin_roots[] = {
        "%s/usr/lib/x86_64-linux-gnu/qt5/plugins",
        "%s/usr/lib/x86_64-linux-gnu/qt6/plugins",
        "%s/usr/lib/qt5/plugins",
        "%s/usr/lib/qt6/plugins",
        NULL,
    };
    for (int i = 0; plugin_roots[i]; ++i) {
        char candidate[PATH_MAX];
        snprintf(candidate, sizeof(candidate), plugin_roots[i], appdir);
        if (is_dir(candidate)) {
            setenv("QT_PLUGIN_PATH", candidate, 1);
            char platforms[PATH_MAX];
            snprintf(platforms, sizeof(platforms), "%s/platforms", candidate);
            if (is_dir(platforms))
                setenv("QT_QPA_PLATFORM_PLUGIN_PATH", platforms, 1);
            break;
        }
    }

    char **child = calloc((size_t)argc + 4, sizeof(char *));
    if (!child) {
        fprintf(stderr, "netmod: out of memory\n");
        return 127;
    }
    child[0] = (char *)"python3";
    child[1] = (char *)"-m";
    child[2] = (char *)"netmod_linux";
    for (int i = 1; i < argc; ++i)
        child[3 + i - 1] = argv[i];

    execvp("python3", child);
    perror("netmod: cannot execute python3");
    return 127;
}
