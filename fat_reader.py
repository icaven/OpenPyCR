import struct


def read_fat_file_raw(raw_device, filename):
    """Read a file from a FAT volume via the raw device, bypassing VFS cache."""
    with open(raw_device, 'rb') as dev:
        # Read BPB (BIOS Parameter Block) from boot sector
        boot = dev.read(512)
        bytes_per_sector = struct.unpack_from('<H', boot, 11)[0]
        sectors_per_cluster = struct.unpack_from('<B', boot, 13)[0]
        reserved_sectors = struct.unpack_from('<H', boot, 14)[0]
        num_fats = struct.unpack_from('<B', boot, 16)[0]
        root_entry_count = struct.unpack_from('<H', boot, 17)[0]  # 0 for FAT32
        sectors_per_fat = struct.unpack_from('<H', boot, 22)[0]

        fat32 = (sectors_per_fat == 0)
        if fat32:
            sectors_per_fat = struct.unpack_from('<I', boot, 36)[0]
            root_cluster = struct.unpack_from('<I', boot, 44)[0]

        bps = bytes_per_sector
        fat_offset = reserved_sectors * bps
        root_offset = fat_offset + num_fats * sectors_per_fat * bps

        target = filename.upper().encode('ascii')

        if not fat32:
            # FAT16: root directory is a fixed region
            dev.seek(root_offset)
            root_data = dev.read(root_entry_count * 32)
            first_cluster, file_size = _find_in_dir(root_data, target)
        else:
            # FAT32: root directory is a cluster chain
            data_offset = root_offset  # for FAT32 this needs cluster arithmetic
            # (omitted for brevity — extend if your device is FAT32)
            raise NotImplementedError("FAT32 not implemented")

        if first_cluster is None:
            return None

        # Locate data region
        data_start = root_offset + root_entry_count * 32

        # Read FAT to follow cluster chain
        dev.seek(fat_offset)
        fat = dev.read(sectors_per_fat * bps)

        content = bytearray()
        cluster = first_cluster
        while cluster < 0xFFF8:  # FAT16 end-of-chain
            cluster_offset = data_start + (cluster - 2) * sectors_per_cluster * bps
            dev.seek(cluster_offset)
            content += dev.read(sectors_per_cluster * bps)
            # Next cluster from FAT
            cluster = struct.unpack_from('<H', fat, cluster * 2)[0]

        return content[:file_size].rstrip(b'\x00').decode('utf-8').strip()


def _find_in_dir(dir_data, target):
    """Find a file in a FAT directory block. Returns (first_cluster, size)."""
    for i in range(0, len(dir_data), 32):
        entry = dir_data[i:i + 32]
        if entry[0] == 0x00:
            break  # no more entries
        if entry[0] == 0xE5:
            continue  # deleted
        if entry[11] & 0x0F == 0x0F:
            continue  # LFN entry
        name = entry[0:8].rstrip(b' ')
        ext = entry[8:11].rstrip(b' ')
        full = name + (b'.' + ext if ext else b'')
        if full == target:
            first_cluster = struct.unpack_from('<H', entry, 26)[0]
            file_size = struct.unpack_from('<I', entry, 28)[0]
            return first_cluster, file_size
    return None, None
