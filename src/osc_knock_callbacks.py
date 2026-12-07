# 板子(经 bridge)发来的 OSC 消息到这里。只管 /knock:来一条 = 敲了一下。
import time
LOG = []          # (电脑时间, 第几帧, 力度) 调试用,只留最近 200 条
def onReceiveOSC(dat, rowIndex, message, byteData, timeStamp, address, args, peer):
	if address == '/knock':
		s = float(args[0]) if args else 1.0
		LOG.append((time.time(), absTime.frame, s)); del LOG[:-200]
		op('/project1/script2_callbacks').module.board_knock(s)
		op('/project1/p2_drv').module.board_knock_time()
	elif address == '/mic':
		if args: op('/project1/p2_drv').module.board_mic(float(args[0]))
	return
