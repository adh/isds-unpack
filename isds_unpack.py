# isds_unpack - A tool to extract contents from ISDS ZFO files.
#
# Copyright (c) 2025 Aleš Hakl
# SPDX-License-Identifier: MIT
#

from asn1crypto import cms
from lxml import etree
import base64
import click
import os
import json

MESSAGE_ATTRIBUTES = [
    "dmID",
    "dbIDSender",
    "dmSender",
    "dmSenderAddress",
    "dmSenderType",
    "dmRecipient",
    "dmRecipientAddress",
    "dmSenderOrgUnit",
    "dmSenderOrgUnitNum",
    "dbIDRecipient",
    "dmRecipientOrgUnit",
    "dmRecipientOrgUnitNum",
    "dmToHands",
    "dmAnnotation",
    "dmRecipientRefNumber",
    "dmSenderRefNumber",
    "dmRecipientIdent",
    "dmSenderIdent",
    "dmLegalTitleLaw",
    "dmLegalTitleYear",
    "dmLegalTitleSect",
    "dmLegalTitlePar",
    "dmLegalTitlePoint",
    "dmPersonalDelivery",
    "dmAllowSubstDelivery",
]

ENVELOPE_ATTRIBUTES = [
    "dmHash",
    "dmQTimestamp",
    "dmDeliveryTime",
    "dmAcceptanceTime",
    "dmMessageStatus",
    "dmAttachmentSize",
]

class ISDSAttachment:
    def __init__(self, xml_tree):
        self.dmFileMetaType = xml_tree.attrib.get('dmFileMetaType')
        self.dmFileDescr = xml_tree.attrib.get('dmFileDescr')
        self.dmMimeType = xml_tree.attrib.get('dmMimeType')
        encoded_content = xml_tree.find('{http://isds.czechpoint.cz/v20}dmEncodedContent')
        self.content = base64.b64decode(encoded_content.text)

class ISDSMessage:
    def __init__(self, xml_tree):
        returned_message = xml_tree.find('{http://isds.czechpoint.cz/v20/message}dmReturnedMessage')
        dm = returned_message.find('{http://isds.czechpoint.cz/v20}dmDm')

        for i in MESSAGE_ATTRIBUTES:
            element = dm.find(f'{{http://isds.czechpoint.cz/v20}}{i}')
            setattr(self, i, element.text if element is not None else None)

        for i in ENVELOPE_ATTRIBUTES:
            element = returned_message.find(f'{{http://isds.czechpoint.cz/v20/message}}{i}')
            setattr(self, i, element.text if element is not None else None)

        files = dm.find('{http://isds.czechpoint.cz/v20}dmFiles')
        self.attachments = []
        for i in files.findall('{http://isds.czechpoint.cz/v20}dmFile'):
            self.attachments.append(ISDSAttachment(i))

    def as_dict(self):
        result = {}
        for i in MESSAGE_ATTRIBUTES + ENVELOPE_ATTRIBUTES:
            result[i] = getattr(self, i)
        result['attachments'] = []
        for attachment in self.attachments:
            result['attachments'].append({
                'dmFileMetaType': attachment.dmFileMetaType,
                'dmFileDescr': attachment.dmFileDescr,
                'dmMimeType': attachment.dmMimeType,
                'content_size': len(attachment.content),
            })
        return result

def unpack_zfo(zfo_data):
    # Parse the ZFO data as a CMS SignedData structure
    content_info = cms.ContentInfo.load(zfo_data)
    signed_data = content_info['content']
    
    # Extract the encapsulated content (the actual XML data)
    eci = signed_data['encap_content_info']
    xml_data = eci['content'].native
    
    # Parse the XML data
    parser = etree.XMLParser(huge_tree=True)
    xml_tree = etree.fromstring(xml_data, parser=parser)

    return ISDSMessage(xml_tree)

@click.command()
@click.argument('zfo_file')
def main(zfo_file):
    with open(zfo_file, 'rb') as f:
        zfo_data = f.read()
    message = unpack_zfo(zfo_data)
    
    if zfo_file.endswith('.zfo'):
        output_dir = zfo_file[:-4]
    else:
        output_dir = zfo_file + '_unpacked'

    os.mkdir(output_dir)

    with open(os.path.join(output_dir, '_meta.json'), 'w', encoding='utf-8') as f:
        json.dump(message.as_dict(), f, ensure_ascii=False, indent=4)
    
    for i in message.attachments:
        filepath = os.path.join(output_dir, i.dmFileDescr)
        with open(filepath, 'wb') as f:
            f.write(i.content)

if __name__ == "__main__":
    main()