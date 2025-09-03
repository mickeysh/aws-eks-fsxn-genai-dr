import os
import uuid
import logging
import time

from db_operations import connect_to_db,create_table, insert_file, find_file_ino, update_file_by_ctime, update_file_scanid_by_id, delete_file_by_id, find_files_by_not_scanid, delete_files_by_not_scanid
from process import handle_file_create, handle_file_delete

logger  = logging.getLogger(__name__)

def scan_directory(path):
    logger.info(f"Files and Directories in {path}")
    for entry in os.scandir(path) :
        if entry.is_file():
            file = {
                "path": os.path.join(path, entry.name),
                "ino": entry.inode(),
                "mtime": entry.stat().st_mtime,
                "ctime": entry.stat().st_ctime
            }
            yield file
        else:
            yield from scan_directory(entry.path)

def check_files(con, scanId, file, opensearch, config):
    fileSnapshot = find_file_ino(con, file['ino'])

    if (fileSnapshot != None):
        if (fileSnapshot[3] == file['mtime']):
            logger.info(f"Existing file - no changes: {file['path'], file['ino']}")
            if (fileSnapshot[4] != file['ctime']):

                logger.info("File attributes changed")
                update_file_by_ctime(con, fileSnapshot[0], file['ctime'])
                # send_message(sqs_url, region, scanId, "attributes", file['path'], file['ino'])
            update_file_scanid_by_id(con, scanId, fileSnapshot[0])
            return
        else:
            logger.info(f"Existing file - with changes: {file['path'], file['ino']}")
            logger.info(f"Deleting file: {fileSnapshot[0]} from internal DB")
            delete_file_by_id(con, fileSnapshot[0])
            handle_file_delete(opensearch, file['ino'], config)
        
            logger.info(f"Inserting new file: {file['path'], file['ino']}")
            fileId = insert_file(con, scanId, file['ino'], file['mtime'], file['ctime'], file['path'])
            # send_message(sqs_url, region, scanId, "modified", file['path'], file['ino'])
    else:
        logger.info(f"New file: {file['path'], file['ino']}")
        fileId = insert_file(con, scanId, file['ino'], file['mtime'], file['ctime'], file['path'])
        # send_message(sqs_url, region, scanId, "created", file['path'], file['ino'])
        # process_file(file['path'],file['ino'], config, mode="upsert")
    handle_file_create(opensearch, file['path'], file['ino'], config)
    # fileId = insert_file(con, scanId, file['ino'], file['mtime'], file['ctime'], file['path'])
    # send_message(sqs_url, region, scanId, "created", file['path'], file['ino'])

    logger.info(f"File ino {file['ino']} persisted in internal db with id {fileId}")

def cleanup_files(con, scanId, opensearch, config):
    files = find_files_by_not_scanid(con, scanId)
    if(len(files) == 0):
        logger.info("No files to delete")
    else:
        delete_files_by_not_scanid(con, scanId)
        for file in files:
            logger.info(f"Deleting file {file[5]} with inode {file[2]} from internal db")
            handle_file_delete(opensearch, file[2], config)
        logger.info(f"Files and documents with scan id different then {scanId} were removed from internal db")


def scan(scanId, opensearch, config):
    logger.info(f"Scanning ths following path for file updates: {config['scan_path']}")
    logger.info(f"Scan ID: {scanId}")

    con = connect_to_db(config["db_path"], config["db_name"])
    create_table(con)
    # sqs_url = create_sqs_queue(input_params["sqs_queue"], input_params["region"])
    
    for file in scan_directory(config["scan_path"]):
        check_files(con, scanId, file, opensearch, config)
    cleanup_files(con, scanId,opensearch, config)
    logger.info(f"Scan ID: {scanId} for path {config['scan_path']} is done")

 
