import psutil

blocked_fstypes = {
    "squashfs",
    "tmpfs",
    "overlay"
}

def check_disk():
    mountpoints = [x.mountpoint for x in psutil.disk_partitions() if x.fstype not in blocked_fstypes]
    disk_usage_list = []
    for mountpoint in mountpoints:
        disk_usage = psutil.disk_usage(mountpoint)
        disk_usage_list.append({
            "mountpoint": mountpoint,
            "total_gb": round(disk_usage.total / 1_000_000_000,2),
            "used_gb": round(disk_usage.used / 1_000_000_000,2),
            "free_gb": round(disk_usage.free / 1_000_000_000,2),
            "percent": round(disk_usage.percent,2)
        })

    return disk_usage_list
            
CHECK_DISK_TOOL = {
    "name": "check_disk",
    "description": (
        "Returnerer diskforbruget for hvert monteret filsystem på serveren, som en liste med "
        "ét objekt pr. mountpoint: mountpoint, total_gb, used_gb, free_gb og percent. "
        "Størrelser er i GB (10^9 bytes) afrundet til 2 decimaler. percent er den brugte andel i procent "
        "som df viser den, inklusive den plads ext4 reserverer til root, så used_gb + free_gb kan være "
        "mindre end total_gb. Snap-images (squashfs), tmpfs og overlay er udeladt. "
        "Brug værktøjet, når en fejl kan skyldes manglende diskplads, f.eks. 'No space left on device', "
        "fejlede skrivninger, en database eller logrotation, der stopper, eller når brugeren spørger om "
        "ledig plads. Værktøjet viser ikke, hvilke filer eller mapper der fylder, og heller ikke "
        "inode-forbrug, så en disk kan være fuld af inodes, selvom percent er lav. "
        "Værktøjet er kun læsende og tager ingen argumenter."
    ),
    "input_schema": {
        "type": "object",
        "properties": {},
        "required": [],
    },
}



if __name__ == "__main__":
    d = check_disk()
    print(d)