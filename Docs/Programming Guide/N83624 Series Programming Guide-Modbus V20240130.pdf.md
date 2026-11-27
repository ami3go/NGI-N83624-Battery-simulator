|        | HunanNext | GenerationInstrumentalT&C | Tech.Co., | Ltd. |
| ------ | --------- | ------------------------- | --------- | ---- |
| N83624 | Series    | Programming               | Guide     |      |
|        | Modbus    | Protocol                  |           |      |
©CopyrightHunanNextGenerationInstrumentalT&CTech.Co.,Ltd.
Version:V20240130
l
| NGI | NGI N83624SeriesProgrammingGuideModbusProtocol |     |     |     |
| --- | ---------------------------------------------- | --- | --- | --- |

HunanNext GenerationInstrumentalT&C Tech.Co., Ltd.
Contents
CONTENTS..............................................................................................................1
1PREFACE...............................................................................................................1
2SAFETYINSTRUCTIONS.........................................................................................2
2.1SafetyNotes.....................................................................................................2
2.2SafetySymbols.................................................................................................2
3MODBUSOVERVIEW............................................................................................3
4COMMUNICATIONCONFIGURATION....................................................................3
5MODBUSRTU/TCPDESCRIPTION.........................................................................3
6MODBUSRTUPROTOCOLFORMAT......................................................................4
6.1MasterComputerReadingMultipleRegisters(0x03)......................................4
6.1.1MasterComputerSending....................................................................4
6.1.2SlaveComputerCorrectReturn............................................................4
6.2MasterComputerWritingMultipleRegisters(0x10).......................................5
6.2.1MasterComputerSending....................................................................5
6.2.2SlaveComputerCorrectReturn............................................................5
7OPERATION..........................................................................................................5
7.1BasicOperation................................................................................................5
7.1.1StatusRegister......................................................................................5
7.1.2EventRegister.......................................................................................6
7.1.3ReadbackVoltage..................................................................................6
7.1.4ReadbackCurrent..................................................................................6
7.1.5ReadbackPower....................................................................................7
7.1.6ReadbackResistance.............................................................................7
7.1.7ChargingCapacity.................................................................................7
7.1.8ON/OFFSwitch......................................................................................7
7.1.9FunctionMode......................................................................................7
7.2SourceMode....................................................................................................8
7.2.1CurrentRange.......................................................................................8
7.2.2ConstantVoltageValue.........................................................................8
7.2.3CurrentLimitValue...............................................................................8
7.2.4Example.................................................................................................9
7.3ChargeMode....................................................................................................9
7.3.1OutputVoltageValue............................................................................9
7.3.2OutputCurrentLimitValue...................................................................9
7.3.3ResistanceValue...................................................................................9
7.3.4ReadbackVoltage................................................................................10
7.3.5Example...............................................................................................10
NGI l NGI N83624SeriesProgrammingGuideModbusProtocol

HunanNext GenerationInstrumentalT&C Tech.Co., Ltd.
7.4SOCEdit..........................................................................................................11
7.4.1FileNo.................................................................................................11
7.4.2TotalSteps...........................................................................................11
7.4.3StepNo................................................................................................11
7.4.4PresentStepCapacity.........................................................................11
7.4.5ConstantVoltageValue.......................................................................12
7.4.6OutputCurrentLimit...........................................................................12
7.4.7SimulationInternalResistance...........................................................12
7.4.8Example...............................................................................................12
7.5SOCTest.........................................................................................................13
7.5.1InitialCapacity.....................................................................................13
7.5.2PresentStep........................................................................................13
7.5.3PresentStepCapacity.........................................................................14
7.5.4OpenCircuitVoltage...........................................................................14
7.5.5ResistanceValueforPresentStep......................................................14
7.6SEQTest..........................................................................................................14
7.6.1SEQFileNo..........................................................................................14
7.6.2TotalSteps...........................................................................................14
7.6.3FileCycleTimes...................................................................................15
7.6.4StepNo................................................................................................15
7.6.5ConstantVoltageValueofEditingStep...............................................15
7.6.6CurrentLimitofEditingStep...............................................................15
7.6.7ResistanceValueofEditingStep.........................................................16
7.6.8DwellTimeofEditingStep..................................................................16
7.6.9LinkStartStep.....................................................................................16
7.6.10LinkStopStep...................................................................................16
7.6.11LinkCycleTimes................................................................................16
7.6.12Example.............................................................................................17
7.7SEQTest..........................................................................................................18
7.7.1SEQFileNo..........................................................................................18
7.7.2PresentStepNo..................................................................................18
7.7.3PresentStepDwellTime.....................................................................18
7.7.4PresentFileCycleTimes......................................................................18
7.7.5Example...............................................................................................19
7.8CANSetting....................................................................................................19
7.8.1SenseRate...........................................................................................19
7.8.2CANID.................................................................................................19
7.8.3ActiveUploadTime.............................................................................20
7.8.4CANBaudRate....................................................................................20
7.8.5ExtensionIDAddress..........................................................................20
7.9Protection......................................................................................................20
7.9.1OVP.....................................................................................................20
7.9.2OCP......................................................................................................20
NGI l NGI N83624SeriesProgrammingGuideModbusProtocol

HunanNext GenerationInstrumentalT&C Tech.Co., Ltd.
7.9.3OPP......................................................................................................21
7.10FaultSimulation(Optional)..........................................................................21
7.11FactoryReset................................................................................................21
7.12SystemSetting..............................................................................................22
7.12.1IP.......................................................................................................22
7.12.2BaudRate..........................................................................................22
7.12.3Beeper...............................................................................................22
7.12.4Language...........................................................................................23
7.12.5NetworkConnection.........................................................................23
7.12.6Power-offMemory...........................................................................23
NGI l NGI N83624SeriesProgrammingGuideModbusProtocol

HunanNext GenerationInstrumentalT&C Tech.Co., Ltd.
1 Preface
DearCustomers,
First of all, we greatly appreciate your choice of N83624 series battery simulator
(N83624 for short). We are also honored to introduce our company, Hunan Next
GenerationInstrumentalT&CTech.Co.,Ltd.(NGIforshort).
AboutCompany
NGI is a professional manufacturer of intelligent equipment and test & control
instruments, committed to developing, manufacturing battery simulators, power
supplies, electronic loads, and many more instruments. The products can be widely
used in the industries of battery, power supply, fuel cell, consumer electronics, new
energyvehicle,semiconductor,etc.
NGI maintains close cooperation with many universities and scientific research
institutions, and maintains close ties with many industry leaders. We strive to
develop high-quality, technology-leading products, provide high-end technologies,
andcontinuetoexplorenewindustrymeasurementandcontrolsolutions.
AboutManual
This manual is applied to N83624 series battery simulator, including programming
guidebased on standardModbus protocol. Thecopyright of the manual is owned by
NGI.Duetotheupgradeofinstrument,thismanualmayberevisedwithoutnoticein
futureversions.
This manual has been reviewed carefully by NGI for the technical accuracy. The
manufacturer declines all responsibility for possible errors in this operation manual,
if due to misprints or errors in copying. The manufacturer is not liable for
malfunctioningiftheproducthasnotcorrectlybeenoperated.
To ensure the safety and correct use of N83624, please read this manual carefully,
especiallythesafetyinstructions.
Pleasekeepthismanualforfutureuse.
Thanksforyourtrustandsupport.
1 NGI l NGI N83624SeriesProgrammingGuideModbusProtocol

|          |              | HunanNext | GenerationInstrumentalT&C |     | Tech.Co., | Ltd. |
| -------- | ------------ | --------- | ------------------------- | --- | --------- | ---- |
| 2 Safety | Instructions |           |                           |     |           |      |
In the operation and maintenance of the instrument, please strictly comply with the
following safety instructions. Any performance regardless of attentions or specific
warnings in other chapters of the manual may impair the protective functions
providedbytheinstrument.
NGIshallnotbeliablefortheresultscausedbytheneglectofthoseinstructions.
| 2.1 Safety | Notes |     |     |     |     |     |
| ---------- | ----- | --- | --- | --- | --- | --- |
 ConfirmtheACinputvoltagebeforesupplyingpower.
 Reliable grounding: Beforeoperation, the instrument mustbe reliablygrounded
toavoidtheelectricshock.

Confirmthefuse:Ensuretohaveinstalledthefusecorrectly.

Do not open the chassis: The operator cannot open the instrument chassis.
Non-professionaloperatorsarenotallowedtomaintainoradjustit.
 Do not operate under hazardous conditions: Do not operate the instrument
underflammableorexplosiveconditions.
 Confirmtheworkingrange:MakesuretheDUTiswithinN83624’sratedrange.
| 2.2 Safety | Symbols |     |     |     |     |     |
| ---------- | ------- | --- | --- | --- | --- | --- |
Please refer to the following table for definitions of international symbols used on
theinstrumentorintheusermanual.
Table1
| Symbol  |                        | Definition | Symbol |                       | Definition  |     |
| ------- | ---------------------- | ---------- | ------ | --------------------- | ----------- | --- |
|         | DC(directcurrent)      |            | N      | Nulllineorneutralline |             |     |
|         | AC(alternatingcurrent) |            | L      | Liveline              |             |     |
|         | ACandDC                |            | I      | Power-on              |             |     |
|         | Three-phasecurrent     |            |        | Power-off             |             |     |
|         | Ground                 |            |        | Back-uppower          |             |     |
|         | Protectiveground       |            |        | Power-onstate         |             |     |
|         | Chassisground          |            |        | Power-offstate        |             |     |
|         | Signalground           |            |        | Riskofelectricshock   |             |     |
|         |                        |            |        | High                  | temperature |     |
| WARNING | Hazardoussign          |            |        |                       |             |     |
warning
| Caution | Becareful |                                                |     | Warning |     |     |
| ------- | --------- | ---------------------------------------------- | --- | ------- | --- | --- |
| 2       |           | l                                              |     |         |     |     |
|         | NGI       | NGI N83624SeriesProgrammingGuideModbusProtocol |     |         |     |     |

HunanNext GenerationInstrumentalT&C Tech.Co., Ltd.
3 Modbus Overview
Modbusprotocol wasoriginallydevelopedbyModicon.Attheendof1979,Modicon
became part of Schneider Automation. Now Modbus is the most popular protocol in
industrial field. This protocol supports traditional serial link RS-232, RS-422, RS-485
and Ethernet. Many industrial equipment including PLC, DCS, smart meters, etc. are
adoptingModbusprotocolasthecommunicationstandardamongthem.
Modbus protocol includes ASCII, RTU, TCP, etc., which does not specify the physical
layer.This protocol definesthe message structure which the controller can recognize
and use, regardless of what kind of network they communicate through. The
standard Modicon controller uses RS232C to achieve serial Modbus. Modbus's ASCII
and RTU protocols stipulate the structure of messages and data, the way of inquiry
and answer. The data communication adopts master/slave method. The master
stationsendsoutadatarequestmessage.Theslavestationsendsdatatothemaster
stationforrespondingtotherequestafterreceivingthecorrectmessage.Themaster
station can also directly send messages to modify the data of slave station to realize
bidirectionalreadingandwriting.
If the data format is not easy for understanding, it is recommended to use the tools
"Modbus Poll", "Modbus Slave" to send and receive data packets, and "AccessPort"
tocapturethecontentsofdatapacketsforanalysis.
4 Communication Configuration
Communicationprotocol:standardModbus
Communicationmethod:LAN,RS232
DefaultIPaddress:192.168.0.123(Itcanbeadjusted.Itwilltakeeffectafterrestart.)
ChannelID:1-24S
UDPportnumber:7000-7024
Note: Port7000 iscommunication board, which canalso control 24channels. Port7001
to 7024 corresponds to channel 1 to 24. It is recommended that users who have
requirementsfordatacollectionspeedcommunicatethroughports7001-7024.
TCPportnumber:7000-7024
Defaultbaudrate:115200
5 Modbus RTU/TCP Description
1) MultiplebytesapplyBig-Endian.
3 NGI l NGI N83624SeriesProgrammingGuideModbusProtocol

|     |     |     | HunanNext |     | GenerationInstrumentalT&C |     |     | Tech.Co., | Ltd. |
| --- | --- | --- | --------- | --- | ------------------------- | --- | --- | --------- | ---- |
2) Thestartingaddressesofallreadableandwritableregistersareevennumbers.
3) Thereadableandwritablenumbersareevennumbers.
4) 4bytesareapplied.
For example, the value of register address 2 is written as 0x12345678. Then the
hexadecimalnumberofthewrittendatapacketis:
0110000200020456781234EE90
5) The read register adopts the function code 0x03. The write register adopts the
functioncode0x10.Otherfunctioncodesarereserved.
6) ID in the following ranges from 1 to 248. Value 255 means a broadcast packet
whichdoesnotneedtobereturned.
| 6 Modbus        |            | RTU          | Protocol                                       |                                        | Format  |          |           |        |     |
| --------------- | ---------- | ------------ | ---------------------------------------------- | -------------------------------------- | ------- | -------- | --------- | ------ | --- |
| 6.1 Master      | Computer   |              |                                                | Reading                                |         | Multiple | Registers | (0x03) |     |
| 6.1.1 Master    |            | Computer     |                                                | Sending                                |         |          |           |        |     |
| ID FunctionCode |            | StartReg     |                                                | RegCount                               |         | Checksum |           |        |     |
| Field           | No.ofBytes |              |                                                | Definition                             |         |          |           |        |     |
| ID              | 1          |              |                                                | Device/cardID                          |         |          |           |        |     |
| FunctionCode    | 1          |              |                                                | Fixedas0x03                            |         |          |           |        |     |
| StartReg        | 2          |              |                                                | Toreadstartregister                    |         |          |           |        |     |
| RegCount        | 2          |              |                                                | Toreadregistercounts                   |         |          |           |        |     |
| Checksum        | 2          |              |                                                | CRCvalueofalldataexceptitself          |         |          |           |        |     |
| 6.1.2 Slave     | Computer   |              | Correct                                        |                                        | Return  |          |           |        |     |
| ID FunctionCode |            | RegDataBytes |                                                |                                        | RegData |          | Checksum  |        |     |
| Field           | No.ofBytes |              |                                                | Definition                             |         |          |           |        |     |
| ID              | 1          |              |                                                | Device/cardID                          |         |          |           |        |     |
| FunctionCode    | 1          |              |                                                | Fixedas0x03                            |         |          |           |        |     |
| RegDataBytes    | 1          |              |                                                | Registerdatabytes,RegCount*2inpractice |         |          |           |        |     |
| RegData         | 2*RegCount |              |                                                | Registerdata                           |         |          |           |        |     |
| Checksum        | 2          |              |                                                | CRCvalueofalldataexceptitself          |         |          |           |        |     |
| 4               |            | l            |                                                |                                        |         |          |           |        |     |
|                 | NGI        |              | NGI N83624SeriesProgrammingGuideModbusProtocol |                                        |         |          |           |        |     |

|              |          | HunanNext | GenerationInstrumentalT&C |           | Tech.Co., | Ltd. |
| ------------ | -------- | --------- | ------------------------- | --------- | --------- | ---- |
| 6.2 Master   | Computer | Writing   | Multiple                  | Registers | (0x10)    |      |
| 6.2.1 Master | Computer | Sending   |                           |           |           |      |
ID FunctionCode StartReg RegCount RegDataBytes RegData Checksum
| Field           | No.ofBytes | Definition                             |          |     |     |     |
| --------------- | ---------- | -------------------------------------- | -------- | --- | --- | --- |
| ID              | 1          | Device/cardID                          |          |     |     |     |
| FunctionCode    | 1          | Fixedas0x10                            |          |     |     |     |
| StartReg        | 2          | Towritestartregister                   |          |     |     |     |
| RegCount        | 2          | Towriteregistercounts                  |          |     |     |     |
| RegDataBytes    | 1          | Registerdatabytes,RegCount*2inpractice |          |     |     |     |
| RegData         | 2*RegCount | Registerdata                           |          |     |     |     |
| Checksum        | 2          | CRCvalueofalldataexceptitself          |          |     |     |     |
| 6.2.2 Slave     | Computer   | Correct                                | Return   |     |     |     |
| ID FunctionCode | StartReg   | RegCount                               | Checksum |     |     |     |
| Field           | No.ofBytes | Definition                             |          |     |     |     |
| ID              | 1          | Device/cardID                          |          |     |     |     |
| FunctionCode    | 1          | Fixedas0x10                            |          |     |     |     |
| StartReg        | 2          | Towritestartregister                   |          |     |     |     |
| RegCount        | 2          | Towriteregistercounts                  |          |     |     |     |
| Checksum        | 2          | CRCvalueofalldataexceptitself          |          |     |     |     |
7 Operation
| 7.1 Basic    | Operation |     |     |     |     |     |
| ------------ | --------- | --- | --- | --- | --- | --- |
| 7.1.1 Status | Register  |     |     |     |     |     |
Address:2
Attribute:RO
Type:Uint32
Byte:4Byte
| 5   | l   |                                                |     |     |     |     |
| --- | --- | ---------------------------------------------- | --- | --- | --- | --- |
|     | NGI | NGI N83624SeriesProgrammingGuideModbusProtocol |     |     |     |     |

HunanNext GenerationInstrumentalT&C Tech.Co., Ltd.
Parameters:Bit0:OnOffstate
Bit1：ovp（overvoltageprotection）
Bit2：ocp（overcurrentprotection）
Bit3：opp（overpowerprotection）
Bit4：otp（overtemperatureprotection）
Bit5：ofp（Voltageandcurrentpresentatportwhenoperating
faultsimulationrelay）
Bit6：omp（Allowsoperationoffaultsimulationrelaysinpowermodeonly,other
modesarenotsupported.）
Bit16-18:Real-timerangeofreadbackvalue(0-highrange,2-lowrange)
7.1.2 Event Register
Address:2
Attribute:WR
Type:Uint32
Byte:4Byte
Parameters:Bit0:OnOffstate
Bit1：ovp（overvoltageprotection）
Bit2：ocp（overcurrentprotection）
Bit3：opp（overpowerprotection）
Bit4：otp（overtemperatureprotection）
Bit5：ofp（Voltageandcurrentpresentatportwhenoperating
faultsimulationrelay）
Bit6：omp（Allowsoperationoffaultsimulationrelaysinpowermodeonly,other
modesarenotsupported.）
Bit16-18:Real-timerangeofreadbackvalue(0-highrange,2-lowrange)
7.1.3 Readback Voltage
Address:6
Attribute:RO
Type:Float
Byte:4Byte
7.1.4 Readback Current
Address:8
Attribute:RO
6 NGI l NGI N83624SeriesProgrammingGuideModbusProtocol

HunanNext GenerationInstrumentalT&C Tech.Co., Ltd.
Type:Float
Byte:4Byte
7.1.5 Readback Power
Address:10
Attribute:RO
Type:Float
Byte:4Byte
7.1.6 Readback Resistance
Address:12
Attribute:RO
Type:Float
Byte:4Byte
7.1.7 Charging Capacity
Address:14
Attribute:RO
Type:Float
Byte:4Byte
7.1.8 ON/OFF Switch
Address:20
Attribute:WR
Type:Uint32
Byte:4Byte
Parameters:0fordisablingoutput,1forenablingoutput
7.1.9 Function Mode
Address:22
Attribute:WR
7 NGI l NGI N83624SeriesProgrammingGuideModbusProtocol

|     |     | HunanNext GenerationInstrumentalT&C | Tech.Co., | Ltd. |
| --- | --- | ----------------------------------- | --------- | ---- |
Type:Uint32
Byte:4Byte
Parameters:0:sourcemode
1:chargemode
3:SOCtestmode.
128:SEQtest
Note: Users can select current range in source mode. For other modes, it defaults as
highrange.
| 7.2 Source    | Mode  |     |     |     |
| ------------- | ----- | --- | --- | --- |
| 7.2.1 Current | Range |     |     |     |
Address:24
Attribute:WR
Type:Uint32
Byte:4Byte
Parameters:0:highrange
2:lowrange
3:autorange
| 7.2.2 Constant | Voltage | Value |     |     |
| -------------- | ------- | ----- | --- | --- |
Address:40
Attribute:WR
Type:Float
Byte:4Byte
| 7.2.3 Current | Limit Value |     |     |     |
| ------------- | ----------- | --- | --- | --- |
Address:42
Attribute:WR
Type:Float
Byte:4Byte
| 8   | l   |                                            |     |     |
| --- | --- | ------------------------------------------ | --- | --- |
| NGI | NGI | N83624SeriesProgrammingGuideModbusProtocol |     |     |

|     |     | HunanNext | GenerationInstrumentalT&C |     |     | Tech.Co., | Ltd. |
| --- | --- | --------- | ------------------------- | --- | --- | --------- | ---- |
7.2.4 Example
Select Source mode and set constant voltage value to 5V, output current limit to
1000mAandcurrentrangetoauto.
| Address | DataType | Read/Write | RegisterValue | Description |        |                  |     |
| ------- | -------- | ---------- | ------------- | ----------- | ------ | ---------------- | --- |
|         |          |            |               | Shut off    | output | for the selected |     |
| 20      | n        | WR         | 0             |             |        |                  |     |
channel
| 22  | n   | WR  | 0    | SetoperationmodetoSourcemode  |            |                  |     |
| --- | --- | --- | ---- | ----------------------------- | ---------- | ---------------- | --- |
| 40  | f   | WR  | 5    | Setconstantvoltagevalueto5V   |            |                  |     |
| 42  | f   | WR  | 1000 | Setoutputcurrentlimitto1000mA |            |                  |     |
| 24  | n   | WR  | 3    | SelectcurrentrangetoAuto      |            |                  |     |
|     |     |     |      | Enable                        | the output | for the selected |     |
| 20  | n   | WR  | 1    |                               |            |                  |     |
channel
Note: The ID is same as the selected channel. It is corresponding. For example, the
selectedchannelis2.TheIDisalso2.
| 7.3 Charge   | Mode    |       |     |     |     |     |     |
| ------------ | ------- | ----- | --- | --- | --- | --- | --- |
| 7.3.1 Output | Voltage | Value |     |     |     |     |     |
Address:60
Attribute:WR
Type:Float
Byte:4Byte
| 7.3.2 Output | Current | Limit | Value |     |     |     |     |
| ------------ | ------- | ----- | ----- | --- | --- | --- | --- |
Address:62
Attribute:WR
Type:Float
Byte:4Byte
| 7.3.3 Resistance | Value |     |     |     |     |     |     |
| ---------------- | ----- | --- | --- | --- | --- | --- | --- |
Address:64
| 9   | l   |                                                |     |     |     |     |     |
| --- | --- | ---------------------------------------------- | --- | --- | --- | --- | --- |
|     | NGI | NGI N83624SeriesProgrammingGuideModbusProtocol |     |     |     |     |     |

|     |     | HunanNext | GenerationInstrumentalT&C |     |     | Tech.Co., | Ltd. |
| --- | --- | --------- | ------------------------- | --- | --- | --------- | ---- |
Attribute:WR
Type:Float
Byte:4Byte
| 7.3.4 Readback | Voltage |     |     |     |     |     |     |
| -------------- | ------- | --- | --- | --- | --- | --- | --- |
Address:66
Attribute:RO
Type:Float
Byte:4Byte
7.3.5 Example
Charge mode includes constant voltage value, current limit value and resistance
value. Under Charge mode, the current range defaults to high range and
nonadjustable.
Select Charge mode and set constant voltage value to 5V, output current limit value
to1000mAandresistanceto3.0mΩ.
| Address | DataType | Read/Write | RegisterValue | Description                        |        |         |          |
| ------- | -------- | ---------- | ------------- | ---------------------------------- | ------ | ------- | -------- |
| 20      | n        | WR         | 0             | Shutoffoutputfortheselectedchannel |        |         |          |
| 22      | n        | WR         | 1             | SetoperationmodetoChargemode       |        |         |          |
| 60      | f        | WR         | 5             | Setconstantvoltagevalueto5V        |        |         |          |
| 62      | f        | WR         | 1000          | Setoutputcurrentlimitto1000mA      |        |         |          |
| 64      | f        | WR         | 3             | Setresistanceto3mΩ                 |        |         |          |
|         |          |            |               | Enable the                         | output | for the | selected |
| 20      | n        | WR         | 1             |                                    |        |         |          |
channel
Note: The ID is same as the selected channel. It is corresponding. For example, the
selectedchannelis2.TheIDisalso2.
| 10  | l   |                                                |     |     |     |     |     |
| --- | --- | ---------------------------------------------- | --- | --- | --- | --- | --- |
|     | NGI | NGI N83624SeriesProgrammingGuideModbusProtocol |     |     |     |     |     |

HunanNext GenerationInstrumentalT&C Tech.Co., Ltd.
7.4 SOC Edit
7.4.1 File No.
Address:98
Attribute:WR
Type:Uint32
Byte:4Byte
Parameter:1-8
7.4.2 Total Steps
Address:100
Attribute:WR
Type:Uint32
Byte:4Byte
Parameter:0-200
7.4.3 Step No.
Address:104
Attribute:WR
Type:Uint32
Byte:4Byte
Parameters:1-200
7.4.4 Present Step Capacity
Address:106
Attribute:WR
Type:Float
Byte:4Byte
Parameters:lessthancapacityvalueofthepreviousstep
11 NGI l NGI N83624SeriesProgrammingGuideModbusProtocol

|       |          |     |     |         | HunanNext |     | GenerationInstrumentalT&C |     | Tech.Co., |     | Ltd. |
| ----- | -------- | --- | --- | ------- | --------- | --- | ------------------------- | --- | --------- | --- | ---- |
| 7.4.5 | Constant |     |     | Voltage | Value     |     |                           |     |           |     |      |
Address:108
Attribute:WR
Type:Float
Byte:4Byte
| 7.4.6 | Output |     | Current |     | Limit |     |     |     |     |     |     |
| ----- | ------ | --- | ------- | --- | ----- | --- | --- | --- | --- | --- | --- |
Address:116
Attribute:WR
Type:Float
Byte:4Byte
| 7.4.7 | Simulation |     |     | Internal |     | Resistance |     |     |     |     |     |
| ----- | ---------- | --- | --- | -------- | --- | ---------- | --- | --- | --- | --- | --- |
Address:110
Attribute:WR
Type:Float
Byte:4Byte
| 7.4.8 | Example |     |     |     |     |     |     |     |     |     |     |
| ----- | ------- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
SOC simulates battery discharge function by battery simulator output. The
parameters for battery discharge need to be set, such as capacity, constant voltage
andresistance.
SelectSOCmode,settotalstepsto3,setbelowparametersfortotalthreesteps.
OutputCurrent
|     | StepNo. |     | Capacity(mAh) |     |     | ConstantVoltage(V) |     |     |     | Resistance(mΩ) |     |
| --- | ------- | --- | ------------- | --- | --- | ------------------ | --- | --- | --- | -------------- | --- |
Limit(mA)
|         | 1   |          |     | 14         |                                            |     | 5.0                                | 1200 |     |     | 100 |
| ------- | --- | -------- | --- | ---------- | ------------------------------------------ | --- | ---------------------------------- | ---- | --- | --- | --- |
|         | 2   |          |     | 13         |                                            |     | 4.0                                | 1100 |     |     | 100 |
|         | 3   |          |     | 12         |                                            |     | 3.0                                | 1000 |     |     | 100 |
| Address |     | DataType |     | Read/Write | RegisterValue                              |     | Description                        |      |     |     |     |
| 20      |     | n        |     | WR         |                                            | 0   | Shutoffoutputfortheselectedchannel |      |     |     |     |
| 22      |     | n        |     | WR         |                                            | 3   | SetoperationmodetoSOCmode          |      |     |     |     |
| 12      |     |          |     | l          |                                            |     |                                    |      |     |     |     |
|         |     |          | NGI | NGI        | N83624SeriesProgrammingGuideModbusProtocol |     |                                    |      |     |     |     |

|               |          | HunanNext | GenerationInstrumentalT&C                  | Tech.Co., | Ltd. |
| ------------- | -------- | --------- | ------------------------------------------ | --------- | ---- |
| 100           | n        | WR        | 3 Setthetotalstepsto3                      |           |      |
| 104           | n        | WR        | 1 SetstepNo.to1                            |           |      |
| 106           | f        | WR        | 14 Setcapacityto14mAhforstep1              |           |      |
| 108           | f        | WR        | 5 Setconstantvoltagevalueto5.0Vforstep1    |           |      |
| 116           | f        | WR        | 1200 Setoutputcurrentlimitto1200mAforstep1 |           |      |
| 110           | f        | WR        | 100 Setresistanceto100mΩforstep1           |           |      |
| 104           | n        | WR        | 2 SetstepNo.to2                            |           |      |
| 106           | f        | WR        | 13 Setcapacityto13mAhforstep2              |           |      |
| 108           | f        | WR        | 4 Setconstantvoltagevalueto4.0Vforstep2    |           |      |
| 116           | f        | WR        | 1100 Setoutputcurrentlimitto1100mAforstep2 |           |      |
| 110           | f        | WR        | 100 Setresistanceto100mΩforstep2           |           |      |
| 104           | n        | WR        | 3 SetstepNo.to3                            |           |      |
| 106           | f        | WR        | 12 Setcapacityto12mAhforstep3              |           |      |
| 108           | f        | WR        | 3 Setconstantvoltagevalueto3.0Vforstep3    |           |      |
| 116           | f        | WR        | 1000 Setoutputcurrentlimitto1000mAforstep3 |           |      |
| 110           | f        | WR        | 100 Setresistanceto100mΩforstep3           |           |      |
| 118           | f        | WR        | 4.8 Setinitialvoltageto4.8V                |           |      |
| 20            | n        | WR        | 1 Enabletheoutputfortheselectedchannel     |           |      |
| 112           | n        | RO        | Obtainpresentoperationstep                 |           |      |
| 114           | f        | RO        | Obtainpresentcapacity                      |           |      |
| 7.5 SOC       | Test     |           |                                            |           |      |
| 7.5.1 Initial | Capacity |           |                                            |           |      |
Address:102
Attribute:RO
Type:Float
Byte:4Byte
| 7.5.2 Present | Step |     |     |     |     |
| ------------- | ---- | --- | --- | --- | --- |
Address:112
Attribute:OR
Type:Uint32
Byte:4Byte
| 13  |     | l                                              |     |     |     |
| --- | --- | ---------------------------------------------- | --- | --- | --- |
|     | NGI | NGI N83624SeriesProgrammingGuideModbusProtocol |     |     |     |

|               | HunanNext     | GenerationInstrumentalT&C |     | Tech.Co., | Ltd. |
| ------------- | ------------- | ------------------------- | --- | --------- | ---- |
| 7.5.3 Present | Step Capacity |                           |     |           |      |
Address:118
Attribute:WR
Type:Float
Byte:4Byte
| 7.5.4 Open Circuit | Voltage |     |     |     |     |
| ------------------ | ------- | --- | --- | --- | --- |
Address:92
Attribute:OR
Type:Float
Byte:4Byte
| 7.5.5 Resistance | Value for | Present | Step |     |     |
| ---------------- | --------- | ------- | ---- | --- | --- |
Address:96
Attribute:OR
Type:Float
Byte:4Byte
7.6 SEQ Test
| 7.6.1 SEQ File | No. |     |     |     |     |
| -------------- | --- | --- | --- | --- | --- |
Address:120
Attribute:WR
Type:Uint32
Byte:4Byte
Parameters:1-10
| 7.6.2 Total Steps |     |     |     |     |     |
| ----------------- | --- | --- | --- | --- | --- |
Address:126
Attribute:WR
Type:Uint32
| 14  | l   |     |     |     |     |
| --- | --- | --- | --- | --- | --- |
NGI NGI N83624SeriesProgrammingGuideModbusProtocol

|     |     | HunanNext | GenerationInstrumentalT&C | Tech.Co., | Ltd. |
| --- | --- | --------- | ------------------------- | --------- | ---- |
Byte:4Byte
Parameters:0-200
| 7.6.3 File Cycle | Times |     |     |     |     |
| ---------------- | ----- | --- | --- | --- | --- |
Address:128
Attribute:WR
Type:Uint32
Byte:4Byte
Parameters:0-100
| 7.6.4 Step | No. |     |     |     |     |
| ---------- | --- | --- | --- | --- | --- |
Address:130
Attribute:WR
Type:Uint32
Byte:4Byte
Parameters:1-200
| 7.6.5 Constant | Voltage | Value | of Editing Step |     |     |
| -------------- | ------- | ----- | --------------- | --- | --- |
Address:132
Attribute:WR
Type:Float
Byte:4Byte
| 7.6.6 Current | Limit | of Editing | Step |     |     |
| ------------- | ----- | ---------- | ---- | --- | --- |
Address:134
Attribute:WR
Type:Float
Byte:4Byte
| 15  | l   |                                                |     |     |     |
| --- | --- | ---------------------------------------------- | --- | --- | --- |
|     | NGI | NGI N83624SeriesProgrammingGuideModbusProtocol |     |     |     |

|                  |       | HunanNext  | GenerationInstrumentalT&C | Tech.Co., | Ltd. |
| ---------------- | ----- | ---------- | ------------------------- | --------- | ---- |
| 7.6.7 Resistance | Value | of Editing | Step                      |           |      |
Address:136
Attribute:WR
Type:Float
Byte:4Byte
| 7.6.8 Dwell | Time | of Editing Step |     |     |     |
| ----------- | ---- | --------------- | --- | --- | --- |
Address:138
Attribute:WR
Type:Uint32
Byte:4Byte
| 7.6.9 Link | Start Step |     |     |     |     |
| ---------- | ---------- | --- | --- | --- | --- |
Address:140
Attribute:WR
Type:Uint32
Byte:4Byte
Parameters:-1to200.-1meansnolink.
| 7.6.10 Link | Stop Step |     |     |     |     |
| ----------- | --------- | --- | --- | --- | --- |
Address:142
Attribute:WR
Type:Uint32
Byte:4Byte
Parameters:-1to200.-1meansnolink.
| 7.6.11 Link | Cycle | Times |     |     |     |
| ----------- | ----- | ----- | --- | --- | --- |
Address:144
Attribute:WR
Type:Uint32
Byte:4Byte
Parameters:range:0-100
| 16  | l   |                                                |     |     |     |
| --- | --- | ---------------------------------------------- | --- | --- | --- |
|     | NGI | NGI N83624SeriesProgrammingGuideModbusProtocol |     |     |     |

|     |     |     |     | HunanNext | GenerationInstrumentalT&C |     |     |     |     | Tech.Co., | Ltd. |
| --- | --- | --- | --- | --------- | ------------------------- | --- | --- | --- | --- | --------- | ---- |
7.6.12 Example
SEQ mode will perform the operation steps one by one in the selected SEQ file. One
stepcanlinktoanotherstep.Cycletimescanalsobeadjustable.
SelectSEQmodeandsetSEQfileNo.to1,totalstepsto3andcycletimesto1.
| Constant |          | Current |            |               |           |                                    |            |              |      |          | LinkCycle |
| -------- | -------- | ------- | ---------- | ------------- | --------- | ---------------------------------- | ---------- | ------------ | ---- | -------- | --------- |
| StepNo.  |          |         |            | Resistance    | DwellTime | LinkStartStep                      |            | LinkStopStep |      |          |           |
|          | Voltage  | Limit   |            |               |           |                                    |            |              |      |          | Times     |
| 1        | 5        | 500     |            | 50            | 10        |                                    | -1         |              | -1   |          | 0         |
| 2        | 4        | 800     |            | 50            | 15        |                                    | -1         |              | -1   |          | 0         |
| 3        | 3        | 1000    |            | 50            | 20        |                                    | -1         |              | -1   |          | 0         |
| Address  | DataType |         | Read/Write | RegisterValue |           | Description                        |            |              |      |          |           |
| 20       | n        |         | WR         |               | 0         | Shutoffoutputfortheselectedchannel |            |              |      |          |           |
| 22       | n        |         | WR         |               | 128       | SetoperationmodetoSEQEdit          |            |              |      |          |           |
| 120      | n        |         | WR         |               | 1         | SetSEQfileNo.to1                   |            |              |      |          |           |
| 126      | n        |         | WR         |               | 3         | Settotalstepsto3                   |            |              |      |          |           |
| 128      | n        |         | WR         |               | 1         | SetSEQfilecycletimesto1            |            |              |      |          |           |
| 130      | n        |         | WR         |               | 1         | SetstepNo.to1                      |            |              |      |          |           |
| 132      | f        |         | WR         |               | 5         | Setvoltageto5Vforstep1             |            |              |      |          |           |
| 134      | f        |         | WR         |               | 500       | Setcurrentto500mAforstep1          |            |              |      |          |           |
| 136      | f        |         | WR         |               | 50        | Setresistanceto50mΩforstep1        |            |              |      |          |           |
| 138      | f        |         | WR         |               | 10        | Setdwelltimeto10sforstep1          |            |              |      |          |           |
| 140      | n        |         | WR         |               | -1        | Setlinkstartstepnumberto-1forstep1 |            |              |      |          |           |
| 142      | n        |         | WR         |               | -1        | Setlinkstopstepnumberto-1forstep1  |            |              |      |          |           |
|          |          |         |            |               |           | Set                                | link cycle | times        | to 0 | for step | 1. Zero   |
| 144      | n        |         | WR         |               | 0         |                                    |            |              |      |          |           |
meansnolink.
| 130 | n   |     | WR  |     | 2   | SetstepNo.to2                      |            |       |      |          |         |
| --- | --- | --- | --- | --- | --- | ---------------------------------- | ---------- | ----- | ---- | -------- | ------- |
| 132 | f   |     | WR  |     | 4   | Setvoltageto4Vforstep2             |            |       |      |          |         |
| 134 | f   |     | WR  |     | 800 | Setcurrentto800mAforstep2          |            |       |      |          |         |
| 136 | f   |     | WR  |     | 50  | Setresistanceto50mΩforstep2        |            |       |      |          |         |
| 138 | f   |     | WR  |     | 15  | Setdwelltimeto15sforstep2          |            |       |      |          |         |
| 140 | n   |     | WR  |     | -1  | Setlinkstartstepnumberto-1forstep2 |            |       |      |          |         |
| 142 | n   |     | WR  |     | -1  | Setlinkstopstepnumberto-1forstep2  |            |       |      |          |         |
|     |     |     |     |     |     | Set                                | link cycle | times | to 0 | for step | 2. Zero |
| 144 | n   |     | WR  |     | 0   |                                    |            |       |      |          |         |
meansnolink.
| 130 | n   |     | WR  |                                            | 3    | SetstepNo.to3              |     |     |     |     |     |
| --- | --- | --- | --- | ------------------------------------------ | ---- | -------------------------- | --- | --- | --- | --- | --- |
| 132 | f   |     | WR  |                                            | 3    | Setvoltageto3Vforstep3     |     |     |     |     |     |
| 134 | f   |     | WR  |                                            | 1000 | Setcurrentto1000mAforstep3 |     |     |     |     |     |
| 17  |     | l   |     |                                            |      |                            |     |     |     |     |     |
|     | NGI |     | NGI | N83624SeriesProgrammingGuideModbusProtocol |      |                            |     |     |     |     |     |

|     |     | HunanNext | GenerationInstrumentalT&C |                                    |          | Tech.Co.,  | Ltd.    |
| --- | --- | --------- | ------------------------- | ---------------------------------- | -------- | ---------- | ------- |
| 136 | f   | WR        | 50                        | Setresistanceto50mΩforstep3        |          |            |         |
| 138 | f   | WR        | 20                        | Setdwelltimeto20sforstep3          |          |            |         |
| 140 | n   | WR        | -1                        | Setlinkstartstepnumberto-1forstep3 |          |            |         |
| 142 | n   | WR        | -1                        | Setlinkstopstepnumberto-1forstep3  |          |            |         |
|     |     |           |                           | Set link cycle                     | times to | 0 for step | 3. Zero |
| 144 | n   | WR        | 0                         |                                    |          |            |         |
meansnolink.
| 7.7 SEQ   | Test     |     |     |     |     |     |     |
| --------- | -------- | --- | --- | --- | --- | --- | --- |
| 7.7.1 SEQ | File No. |     |     |     |     |     |     |
Address:122
Attribute:WR
Type:Uint32
Byte:4Byte
Parameters:1-10
| 7.7.2 Present | Step | No. |     |     |     |     |     |
| ------------- | ---- | --- | --- | --- | --- | --- | --- |
Address:124
Attribute:RO
Type:Uint32
Byte:4Byte
| 7.7.3 Present | Step | Dwell Time |     |     |     |     |     |
| ------------- | ---- | ---------- | --- | --- | --- | --- | --- |
Address:146
Attribute:RO
Type:Float
Byte:4Byte
| 7.7.4 Present | File | Cycle Times |     |     |     |     |     |
| ------------- | ---- | ----------- | --- | --- | --- | --- | --- |
Address:148
Attribute:RO
Type:Uint32
| 18  | l   |                                                |     |     |     |     |     |
| --- | --- | ---------------------------------------------- | --- | --- | --- | --- | --- |
|     | NGI | NGI N83624SeriesProgrammingGuideModbusProtocol |     |     |     |     |     |

|     |     | HunanNext | GenerationInstrumentalT&C | Tech.Co., | Ltd. |
| --- | --- | --------- | ------------------------- | --------- | ---- |
Byte:4Byte
7.7.5 Example
RunSEQfileNo.1andobtainthecorrespondingparameters.
| Address | DataType | Read/Write RegisterValue | Description |     |     |
| ------- | -------- | ------------------------ | ----------- | --- | --- |
Shut off output for the selected
| 20  | n   | WR  | 0   |     |     |
| --- | --- | --- | --- | --- | --- |
channel
| 22  | n   | WR  | 128 SetoperationmodetoSEQTest |     |     |
| --- | --- | --- | ----------------------------- | --- | --- |
| 122 | n   | W   | 1 SetSEQfileNo.to1            |     |     |
Enabletheoutputfortheselected
| 20  | n   | WR  | 1   |     |     |
| --- | --- | --- | --- | --- | --- |
channel
| 122         | n       | R   | ObtainSEQfileNo.     |     |     |
| ----------- | ------- | --- | -------------------- | --- | --- |
| 124         | n       | RO  | ObtainpresentstepNo. |     |     |
| 146         | f       | RO  | Obtainthedwelltime   |     |     |
| 148         | n       | RO  | Obtainthecycletimes  |     |     |
| 7.8 CAN     | Setting |     |                      |     |     |
| 7.8.1 Sense | Rate    |     |                      |     |     |
Address:228
Attribute:WR
Type:Uint32
Byte:4Byte
Parameter:0-10ms;1-120ms;2-480ms
| 7.8.2 CAN | ID  |     |     |     |     |
| --------- | --- | --- | --- | --- | --- |
Address:210
Attribute:RO
Type:Uint32
Byte:4Byte
Default:CHID,1to24
Note: When changing CAN setting, users need to turn on power-off memory first,
andthenrebootthedeviceaftermodifyingtheCANsettingparameters.
| 19  | l   |                                                |     |     |     |
| --- | --- | ---------------------------------------------- | --- | --- | --- |
|     | NGI | NGI N83624SeriesProgrammingGuideModbusProtocol |     |     |     |

HunanNext GenerationInstrumentalT&C Tech.Co., Ltd.
7.8.3 Active Upload Time
Address:212
Attribute:WR
Type:Uint32
Byte:4Byte
Parameter:0foroff,minimumtimeintervalover60
Unit:ms
7.8.4 CAN Baud Rate
Address:214
Attribute:WR
Type:Uint32
Byte:4Byte
Parameter:Defaultas50k
7.8.5 Extension ID Address
Address:216
Attribute:RO
Type:Uint32
Byte:4Byte
Default:CHID,1to24
7.9 Protection
7.9.1 OVP
Address:200
Attribute:WR
Type:Float
Byte:4Byte
7.9.2 OCP
Address:202
Attribute:WR
20 NGI l NGI N83624SeriesProgrammingGuideModbusProtocol

HunanNext GenerationInstrumentalT&C Tech.Co., Ltd.
Type:Float
Byte:4Byte
7.9.3 OPP
Address:204
Attribute:WR
Type:Float
Byte:4Byte
7.10 Fault Simulation (Optional)
Address:180
Attribute:WR
Type:Uint32
Byte:4Byte
Parameters:0forNormal
1forOpenpositive
4forOpennegative
8forOutputshorted
96forReversepolarity
Note: Fault simulation is only allowed to operate in power mode, other modes are
not supported, otherwise the Bit6 bit omp of the channel event return value will be
setto1;
Please make sure that there is no voltage or current at the port when starting fault
simulation; it is recommended to turn off the output first and wait until the voltage
or current is 0 beforeoperating the fault simulation relay; otherwise, the Bit5 bit ofp
will be set to 1 to indicate that the user is not permitted to operate the fault
simulationrelayelectrically,soastopreventpermanentdamagetotherelay.
7.11 Factory Reset
Address:382
Attribute:WR
Type:Uint32
Byte:4Byte
Parameters:1
ExecutingtheFactoryResetcommandresetsthefollowingparametersofthedevice:
1.Resetsthevoltageandoutputcurrentlimitto0inpowermode;
21 NGI l NGI N83624SeriesProgrammingGuideModbusProtocol

HunanNext GenerationInstrumentalT&C Tech.Co., Ltd.
2.Resetthevoltage,currentandinternalresistanceto0underchargingmode;
3.ResetfiletothedefaultfileunderSOCEdit;
4. Reset protection value (over-voltage, over-current, over-power protection, etc.) to
0;
5.Clearallthesequencerunningfiles,andsetSEQfilestepto0;
6.ResetCANIDtochannelID,baudrateto250K,andactiveuploadtimeto0.
7. Reset the device IP to 192.168.0.123, device ID to 1, serial port rate to 115200,
samplingspeedtomediumspeed,power-offmemoryoff.
Note: After restoring the factory settings, it takesabout 10s because it needsto save
thedatatothememory.
7.12 System Setting
7.12.1 IP
Address:61512
Attribute:WR
Type:int
Byte:4Byte
Parameter: Dot decimal representation: such as IP for 192.168.0.123, converted to
hexadecimalas:C0A8007B;thenreadthedataas:7B00A8C0,thebig-endformat.
If users want to set the IP to 192.168.0.124, converted to hexadecimal as: C0 A8 00
7C,thenthedatawrittenis:7C00A8C0.
Note:Effectiveforchannel1writeonly
7.12.2 Baud Rate
Address:17996
Attribute:WR
Type:int
Byte:4Byte
Parameter:seriesbaudratesetting:9600,19200,38400,57600,115200
Note:Effectiveforchannel1writeonly
7.12.3 Beeper
Address:24000
Attribute:WR
22 NGI l NGI N83624SeriesProgrammingGuideModbusProtocol

HunanNext GenerationInstrumentalT&C Tech.Co., Ltd.
Type:int
Byte:4Byte
Parameter:0-OFF;1-ON
Note:Effectiveforchannel1writeonly
7.12.4 Language
Address:24002
Attribute:WR
Type:int
Byte:4Byte
Parameter:0-Chinese,1-English
Note:Effectiveforchannel1writeonly
7.12.5 Network Connection
Address:17990
Attribute:WR
Type:int
Byte:4Byte
Parameter:0-UDP,1-TCP
Note:Effectiveforchannel1writeonly
7.12.6 Power-off Memory
Address:62374
Attribute:WR
Type:int
Byte:4Byte
Parameter:0-unsave;1-save
23 NGI l NGI N83624SeriesProgrammingGuideModbusProtocol