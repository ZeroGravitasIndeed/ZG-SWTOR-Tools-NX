def resources_version(resources_dir):
    '''
    Reads a resources folder's version.txt and returns
    its database version date as an int for ease of
    comparisons.
    
    Sadly, there is no way to detect Game Update versions
    which would make easier to determine things. 
    '''
    
    from pathlib import Path
    from datetime import datetime

    version_text_filepath = Path(resources_dir) / "version.txt"
    
    # utf-8-sig also handles a byte order mark, if one is present.
    lines = version_text_filepath.read_text(encoding="utf-8-sig").splitlines()
    
    # Split on the first "=" and skip any line that has none.
    dbVersion_date_time = None
    for line in lines:
        if "dbVersion=" in line:
            dbVersion_date_time = line.split("dbVersion=")[1]
            break
    return int(dbVersion_date_time)
