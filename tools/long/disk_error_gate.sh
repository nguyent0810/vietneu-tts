#!/bin/sh
# Return 3 when a render log reports insufficient disk space.
grep -qiE 'Low disk|đĩa không đủ chỗ|disk_shortfall' "$1" && exit 3
exit 0
