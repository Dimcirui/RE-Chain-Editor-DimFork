#Author: NSA Cloud
import bpy
from bpy.props import (StringProperty,
					   BoolProperty,
					   IntProperty,
					   FloatProperty,
					   FloatVectorProperty,
					   EnumProperty,
					   PointerProperty,
					   CollectionProperty,
					   )


import math
import struct
import functools
from contextlib import contextmanager

from .pymmh3 import hash_wide

from .file_re_chain2 import Chain2SettingsSubData
from .re_chain_shapes import chainShapeData,pairJointHash,toSigned32

from .re_chain_presets import reloadPresets
from .re_chain_names import LINK_MODE_NAMES,useLegacyNames

#V2 - Removed AttrFlags enum, replaced with a pseudo enum using int value and operator due to large variations in values

#Object.children scans every object in the file on each access and an export reads it for every node,
#so while exportChildren is active objChildren reads a parent -> children map built once instead
_childrenMap = None

def objChildren(obj):
	#obj.children, in the same order (bpy.data.objects order)
	if _childrenMap == None:
		return obj.children
	return _childrenMap.get(obj,())

@contextmanager
def exportChildren():
	#Only for code that doesn't parent, unparent, add or remove objects while it runs; nests (the outermost map is used)
	global _childrenMap
	if _childrenMap != None:
		yield
		return
	childrenMap = {}
	for obj in bpy.data.objects:
		if obj.parent != None:
			childrenMap.setdefault(obj.parent,[]).append(obj)
	_childrenMap = childrenMap
	try:
		yield
	finally:
		_childrenMap = None

def withExportChildren(func):
	@functools.wraps(func)
	def wrapper(*args,**kwargs):
		with exportChildren():
			return func(*args,**kwargs)
	return wrapper

def filterChainCollection(self, collection):
	#I messed up with the mesh editor and accidentally left the type of mdf collections as RE_CHAIN_COLLECTION, so this long check is needed
    return True if ((collection.get("~TYPE") == "RE_CHAIN_COLLECTION" or collection.get("~TYPE") == "RE_CLSP_COLLECTION") and (".chain" in collection.name or ".clsp" in collection.name)) else False

def getOwningChainCollection(obj):
	#Settings, groups, collisions and links live in child collections, so walk up to the chain collection
	parentDict = {}
	for collection in bpy.data.collections:
		for child in collection.children:
			parentDict[child.name] = collection
	for collection in obj.users_collection:
		visited = set()
		while collection is not None and collection.name not in visited:
			visited.add(collection.name)
			if filterChainCollection(None,collection):
				return collection
			collection = parentDict.get(collection.name)
	return None

def filterChainSetting(self, obj):
    return True if (obj.get("TYPE") == "RE_CHAIN_CHAINSETTINGS" and bpy.context.scene.re_chain_toolpanel.chainCollection != None and obj.name in bpy.context.scene.re_chain_toolpanel.chainCollection.all_objects) else False
def filterChainGroup(self, obj):
    return True if (obj.get("TYPE") == "RE_CHAIN_CHAINGROUP" and bpy.context.scene.re_chain_toolpanel.chainCollection != None and obj.name in bpy.context.scene.re_chain_toolpanel.chainCollection.all_objects) else False


def update_chainFromBoneName(self, context):
	if self.experimentalPoseModeOptions:
		self.chainFromBoneLabelName = "Create Chain From Selection"
	else:
		self.chainFromBoneLabelName = "Create Chain From Bone"

def update_angleLimitSize(self, context):
	for obj in bpy.data.objects:
		if obj.get("TYPE",None) == "RE_CHAIN_NODE_FRAME":
			obj.empty_display_size = self.angleLimitDisplaySize

def update_angleLimitConeVis(self, context):
	for obj in bpy.data.objects:
		if obj.get("TYPE",None) == "RE_CHAIN_NODE_FRAME_HELPER" and not obj.get("isLastNode"):
			obj.hide_viewport = not self.showAngleLimitCones

def update_collisionColor(self, context):
	if "ChainCollisionMat" in bpy.data.materials:
		mat = bpy.data.materials["ChainCollisionMat"]
		mat.diffuse_color = self.collisionColor
		mat.node_tree.nodes[0].inputs["Base Color"].default_value = bpy.context.scene.re_chain_toolpanel.collisionColor
		mat.node_tree.nodes[0].inputs["Alpha"].default_value = bpy.context.scene.re_chain_toolpanel.collisionColor[3]
def update_chainLinkColor(self, context):
	if "ChainLinkMat" in bpy.data.materials:
		mat = bpy.data.materials["ChainLinkMat"]
		mat.diffuse_color = self.chainLinkColor
		mat.node_tree.nodes[0].inputs["Base Color"].default_value = bpy.context.scene.re_chain_toolpanel.chainLinkColor
		mat.node_tree.nodes[0].inputs["Alpha"].default_value = bpy.context.scene.re_chain_toolpanel.chainLinkColor[3]
def update_chainLinkCollisionColor(self, context):
	if "ChainLinkColMat" in bpy.data.materials:
		mat = bpy.data.materials["ChainLinkColMat"]
		mat.diffuse_color = self.chainLinkCollisionColor
		mat.node_tree.nodes[0].inputs["Base Color"].default_value = bpy.context.scene.re_chain_toolpanel.chainLinkCollisionColor
		mat.node_tree.nodes[0].inputs["Alpha"].default_value = bpy.context.scene.re_chain_toolpanel.chainLinkCollisionColor[3]
def update_coneColor(self, context):
	if "ChainConeMat" in bpy.data.materials:
		mat = bpy.data.materials["ChainConeMat"]
		mat.diffuse_color = self.coneColor
		mat.node_tree.nodes[0].inputs["Base Color"].default_value = bpy.context.scene.re_chain_toolpanel.coneColor
		mat.node_tree.nodes[0].inputs["Alpha"].default_value = bpy.context.scene.re_chain_toolpanel.coneColor[3]

def update_coneSubGroupColor(self, context):
	if "ChainConeSubGroupMat" in bpy.data.materials:
		mat = bpy.data.materials["ChainConeSubGroupMat"]
		mat.diffuse_color = self.coneSubGroupColor
		mat.node_tree.nodes[0].inputs["Base Color"].default_value = bpy.context.scene.re_chain_toolpanel.coneSubGroupColor
		mat.node_tree.nodes[0].inputs["Alpha"].default_value = bpy.context.scene.re_chain_toolpanel.coneSubGroupColor[3]
			
def update_chainGroupColor(self, context):
	if "ChainGroupMat" in bpy.data.materials:
		mat = bpy.data.materials["ChainGroupMat"]
		mat.diffuse_color = self.chainGroupColor
		mat.node_tree.nodes[0].inputs["Base Color"].default_value = bpy.context.scene.re_chain_toolpanel.chainGroupColor
		mat.node_tree.nodes[0].inputs["Alpha"].default_value = bpy.context.scene.re_chain_toolpanel.chainGroupColor[3]
def update_RelationLinesVis(self, context):
	bpy.context.space_data.overlay.show_relationship_lines = self.showRelationLines


def angleLimitConeScale(nodeObj,size):
	"""The (x, y, z) scale of a node's angle limit cone helper, in its frame (the cone's axis is X). Each mode's
	shape as MH Wilds clamps the swing: Cone and
	Elliptic are round (Elliptic runs the Cone code); Hinge keeps the frame's X-Y plane (Z flat). Oval and Cone Box
	keep the scale: the cone tree shapes them. Free, a 0 limit or one over 360 degrees clamp nothing: hidden."""
	from math import sin,pi
	node = nodeObj.re_chain_chainnode
	full = node.angleLimitRad
	if node.angleMode == "0" or full <= 0.0 or full > 2.0 * pi + 1e-6:
		return (0.0,0.0,0.0)#nothing to draw (a helper with no children: a zero scale is safe)
	#Oval and Cone Box are shaped by the cone tree; Hinge is flat
	z = 0.01 if node.angleMode == "2" else 1.0
	return (size,size,size * z)

def angleLimitFrameParentBone(nodeObj):
	"""The bone whose rotation the node's angle limit frame is in: MH Wilds takes the PARENT bone's (node i-1's
	for later nodes, the joint the chain hangs from for the first; "" = the armature object itself)."""
	constraint = nodeObj.constraints.get("BoneName")
	if constraint == None or constraint.target == None or constraint.target.type != "ARMATURE":
		return None
	bone = constraint.target.data.bones.get(constraint.subtarget)
	if bone == None:
		return None
	return bone.parent.name if bone.parent != None else ""

def setConeInputs(nodeObj,helperObj,context = None):
	"""Give a cone helper the node's angle, Angle Mode and Angle Limit Distance, and its scale."""
	modifier = helperObj.modifiers.get("REChainGeometryNodes")
	if modifier == None or modifier.node_group == None:
		return
	node = nodeObj.re_chain_chainnode
	keys = ("Input_0","Input_1","Input_2") if bpy.app.version < (4,0,0) else ("Socket_0","Socket_1","Socket_2")
	modifier[keys[0]] = node.angleLimitRad
	sockets = modifier.node_group.inputs if bpy.app.version < (4,0,0) else [item for item in modifier.node_group.interface.items_tree if item.item_type == 'SOCKET' and item.in_out == 'INPUT']
	if len(sockets) >= 3:
		modifier[keys[1]] = int(node.angleMode)
		modifier[keys[2]] = node.angleLimitDistance
	modifier.node_group.interface_update(context or bpy.context)
	helperObj.scale = angleLimitConeScale(nodeObj,bpy.context.scene.re_chain_toolpanel.coneDisplaySize)

def coneHelpers(nodeObj):
	return [frameChild for child in nodeObj.children if child.get("TYPE",None) == "RE_CHAIN_NODE_FRAME"
			for frameChild in child.children if frameChild.get("TYPE",None) == "RE_CHAIN_NODE_FRAME_HELPER"]

def fixAngleLimitFrame(nodeObj,context = None):
	"""Put the node's frame on its parent bone (the node object copies the parent bone's rotation; the frame's
	local rotation stays the file's angleLimitDirection) and give its cone the current drawing and shape."""
	from .re_chain_geoNodes import getConeGeoNodeTree
	parentBone = angleLimitFrameParentBone(nodeObj)
	rotation = nodeObj.constraints.get("BoneRotation")
	if parentBone != None and rotation != None:
		rotation.subtarget = parentBone
	nodeObj["angleLimitFrameOnParent"] = 1
	for child in nodeObj.children:
		if child.get("TYPE",None) == "RE_CHAIN_NODE_FRAME":
			for frameChild in child.children:
				if frameChild.get("TYPE",None) == "RE_CHAIN_NODE_FRAME_HELPER" and "REChainGeometryNodes" in frameChild.modifiers:
					modifier = frameChild.modifiers["REChainGeometryNodes"]
					isSubGroup = modifier.node_group != None and "SubGroup" in modifier.node_group.name
					modifier.node_group = getConeGeoNodeTree(isSubGroup = isSubGroup)
					setConeInputs(nodeObj,frameChild,context)

def update_coneSize(self, context):
	for obj in bpy.data.objects:
		if obj.get("TYPE",None) == "RE_CHAIN_NODE_FRAME_HELPER":
			
			nodeObj = obj.parent.parent if obj.parent != None and obj.parent.parent != None and obj.parent.parent.get("TYPE") == "RE_CHAIN_NODE" else None
			obj.scale = angleLimitConeScale(nodeObj,self.coneDisplaySize) if nodeObj != None else (self.coneDisplaySize,)*3
def update_groupSize(self, context):
	for obj in bpy.data.objects:
		if obj.get("TYPE",None) == "RE_CHAIN_CHAINGROUP" and obj.type == "CURVE":
			
			obj.data.bevel_depth = self.groupDisplaySize

def update_AngleLimitMode(self, context):
	obj = self.id_data
	#Get child frame, then get the angle limt cone from frame
	if type(obj).__name__ == "Object":#Check if it's an object to prevent issues with clipboard 
		if obj.get("TYPE",None) == "RE_CHAIN_NODE":
			for frameChild in coneHelpers(obj):
				setConeInputs(obj,frameChild,context)
							
def update_AngleLimitRad(self, context):
	obj = self.id_data
	#Get child frame, then get the angle limt cone from frame
	if type(obj).__name__ == "Object":#Check if it's an object to prevent issues with clipboard 
		if obj.get("TYPE",None) == "RE_CHAIN_NODE":
			for child in obj.children:
				if child.get("TYPE",None) == "RE_CHAIN_NODE_FRAME":
					for frameChild in child.children:
						if frameChild.get("TYPE",None) == "RE_CHAIN_NODE_FRAME_HELPER":
							
							setConeInputs(obj,frameChild,context)
								#print("Set modifier value")
							#frameChild.data.spot_size = obj.re_chain_chainnode.angleLimitRad

def nodeCapsuleObject(nodeObj):
	"""The capsule drawing of a chain node, or None. A duplicated node carries the original's reference, which
	points back at the original node: that is not its own."""
	capsuleObj = nodeObj.get("capsuleObject",None)
	if capsuleObj != None and capsuleObj.get("chainNode",None) == nodeObj:
		return capsuleObj
	return None

def nodeCapsuleCollection(nodeObj):
	"""The collection the node capsule drawings go in, a child of the node's chain collection (like Chain Links),
	kept below its other child collections so they do not crowd the chain's own objects. A node outside every chain
	collection uses its own collection. None when the node is in no collection."""
	from .blender_re_chain import getCollection,keepNodeCapsuleCollectionLast
	parent = getOwningChainCollection(nodeObj)
	if parent == None:
		parent = nodeObj.users_collection[0] if nodeObj.users_collection else None
	if parent == None or parent.get("TYPE",None) == "RE_CHAIN_NODE_CAPSULE_COLLECTION":
		return parent
	for child in parent.children:
		if child.get("TYPE",None) == "RE_CHAIN_NODE_CAPSULE_COLLECTION":
			keepNodeCapsuleCollectionLast(parent)
			return child
	collection = getCollection(f"Node Capsules - {parent.name}",parent,makeNew = True)
	collection["TYPE"] = "RE_CHAIN_NODE_CAPSULE_COLLECTION"
	return collection

def nodeCapsuleRoot(collection):
	"""The empty the capsule drawings of a capsule collection are parented to, so the Outliner shows them as one
	closed row. It sits at the origin and draws nothing."""
	from .blender_re_chain import createCurveEmpty,lockObjTransforms
	for obj in collection.objects:
		if obj.get("TYPE",None) == "RE_CHAIN_NODE_CAPSULE_ROOT":
			return obj
	rootObj = createCurveEmpty(collection.name,[("TYPE","RE_CHAIN_NODE_CAPSULE_ROOT")],None,collection)
	lockObjTransforms(rootObj)
	rootObj.hide_select = True
	return rootObj

def updateNodeCapsule(nodeObj):
	"""Create, refresh or remove the capsule drawing of a Capsule node. The game uses no capsule on the last node,
	and collides with none when the two stretch rates add up to 1 or less: then nothing is drawn.

	The drawing is its own object, not a child of the node: code that walks a node's children takes a second
	child for the next node."""
	from .re_chain_geoNodes import getNodeCapsuleGeoNodeTree
	from .blender_re_chain import createCurveEmpty,lockObjTransforms
	node = nodeObj.re_chain_chainnode
	nextNode = next((child for child in nodeObj.children if child.get("TYPE",None) == "RE_CHAIN_NODE"),None)
	capsuleObj = nodeCapsuleObject(nodeObj)
	if node.collisionShape != "2" or nextNode == None:
		if capsuleObj != None:
			bpy.data.objects.remove(capsuleObj)
			del nodeObj["capsuleObject"]
		return None
	collection = nodeCapsuleCollection(nodeObj)
	if capsuleObj == None:
		capsuleObj = createCurveEmpty(nodeObj.name + " CAPSULE",[("TYPE","RE_CHAIN_NODE_CAPSULE")],None,collection)
		capsuleObj["chainNode"] = nodeObj
		nodeObj["capsuleObject"] = capsuleObj
		lockObjTransforms(capsuleObj)
		capsuleObj.hide_select = True
		capsuleObj.modifiers.new(name="REChainGeometryNodes",type='NODES')
		try:
			capsuleObj.show_in_front = bpy.context.scene.re_chain_toolpanel.drawCollisionsThroughObjects
		except Exception:
			pass
	#Drawings made before the capsule collection, or before the wireframe, move over on a redraw; so do drawings left
	#in a capsule collection under a child collection the node was once in, which goes once empty
	if collection != None and collection not in capsuleObj.users_collection:
		for oldCollection in list(capsuleObj.users_collection):
			oldCollection.objects.unlink(capsuleObj)
			removeEmptyNodeCapsuleCollection(oldCollection)
		collection.objects.link(capsuleObj)
	#Drawings made before the root empty are parented to it on a redraw
	if collection != None:
		rootObj = nodeCapsuleRoot(collection)
		if capsuleObj.parent != rootObj:
			capsuleObj.parent = rootObj
			capsuleObj.matrix_parent_inverse.identity()
	capsuleObj.display_type = 'WIRE'
	modifier = capsuleObj.modifiers["REChainGeometryNodes"]
	nodeGroup = getNodeCapsuleGeoNodeTree()
	if modifier.node_group != nodeGroup:
		modifier.node_group = nodeGroup
	keys = [f"Input_{i}" for i in range(5)] if bpy.app.version < (4,0,0) else [f"Socket_{i}" for i in range(5)]
	collides = node.capsuleStretchRate0 + node.capsuleStretchRate1 > 1.0
	for key, value in zip(keys,(nodeObj,nextNode,node.collisionRadius if collides else 0.0,node.capsuleStretchRate0,node.capsuleStretchRate1)):
		modifier[key] = value
	nodeGroup.interface_update(bpy.context)
	return capsuleObj

def removeEmptyNodeCapsuleCollection(collection):
	"""Remove a capsule collection that holds nothing but its root empty."""
	if collection.get("TYPE",None) == "RE_CHAIN_NODE_CAPSULE_COLLECTION" and len(collection.children) == 0 and all(obj.get("TYPE",None) == "RE_CHAIN_NODE_CAPSULE_ROOT" for obj in collection.all_objects):
		for obj in list(collection.all_objects):
			bpy.data.objects.remove(obj)
		bpy.data.collections.remove(collection)

def removeOrphanNodeCapsules():
	"""Remove the capsule drawings whose node was deleted (Blender clears the reference) or no longer points back at
	them, along with capsule collections left empty. Returns whether anything was removed."""
	orphans = [obj for obj in bpy.data.objects if obj.get("TYPE",None) == "RE_CHAIN_NODE_CAPSULE"
		and (obj.get("chainNode",None) == None or nodeCapsuleObject(obj["chainNode"]) != obj)]
	if not orphans:
		return False
	collections = {collection for obj in orphans for collection in obj.users_collection}
	for obj in orphans:
		bpy.data.objects.remove(obj)
	for collection in collections:
		removeEmptyNodeCapsuleCollection(collection)
	return True

def update_NodeCapsule(self, context):
	obj = self.id_data
	if type(obj).__name__ == "Object" and obj.get("TYPE",None) == "RE_CHAIN_NODE":#Not the clipboard
		updateNodeCapsule(obj)

def update_NodeRadius(self, context):
	obj = self.id_data
	if type(obj).__name__ == "Object":#Check if it's an object to prevent issues with clipboard 
		if obj.re_chain_chainnode.collisionRadius != 0:
			obj.empty_display_size = obj.re_chain_chainnode.collisionRadius# * 100
		else:
			obj.empty_display_size = 0.01
		if obj.get("TYPE",None) == "RE_CHAIN_NODE":
			updateNodeCapsule(obj)


#A box or plane object is its own transform (re_chain_shapes); its radius and offsets are only the file's values
SHAPE_OBJECT_TYPES = ("RE_CHAIN_COLLISION_BOX","RE_CHAIN_COLLISION_PLANE")
def update_CollisionRadius(self, context):
	obj = self.id_data
	if type(obj).__name__ == "Object" and obj.get("TYPE",None) not in SHAPE_OBJECT_TYPES:#Check if it's an object to prevent issues with clipboard 
		if obj.get("TYPE",None) != "RE_CHAIN_COLLISION_CAPSULE_ROOT":
			#if obj.re_chain_chaincollision.radius != 0:
				#obj.empty_display_size = obj.re_chain_chaincollision.radius# * 100
			#else:
				#obj.empty_display_size = 0.01
			obj.scale = [obj.re_chain_chaincollision.radius]*3
		else:
			for child in obj.children:
				if child.get("TYPE",None) == "RE_CHAIN_COLLISION_CAPSULE_START" or child.get("TYPE",None) == "RE_CHAIN_COLLISION_CAPSULE_END":
					#if obj.re_chain_chaincollision.radius != 0:
						#child.empty_display_size = obj.re_chain_chaincollision.radius# * 100
					#else:
						#child.empty_display_size = 0.01
					if obj.re_chain_chaincollision.chainCollisionShape != "5":
						child.scale = [obj.re_chain_chaincollision.radius]*3#If tapered capsule, don't scale end bone
					else:
						if child.get("TYPE") == "RE_CHAIN_COLLISION_CAPSULE_START":
							child.scale = [obj.re_chain_chaincollision.radius]*3
						 
def update_EndCollisionRadius(self, context):
	obj = self.id_data
	if type(obj).__name__ == "Object":#Check if it's an object to prevent issues with clipboard 
		if obj.get("TYPE",None) == "RE_CHAIN_COLLISION_CAPSULE_ROOT":
			for child in obj.children:
				if child.get("TYPE",None) == "RE_CHAIN_COLLISION_CAPSULE_END" and obj.re_chain_chaincollision.chainCollisionShape == "5":
					child.scale = [obj.re_chain_chaincollision.endRadius]*3#If tapered capsule, don't scale end bone
def update_NodeNameVis(self, context):
	for obj in bpy.data.objects:
		if obj.get("TYPE",None) == "RE_CHAIN_NODE" and not obj.get("isSubGroupNode"):
			obj.show_name = self.showNodeNames

def update_CollisionNameVis(self, context):
	collisionTypes = [
		"RE_CHAIN_COLLISION_SINGLE",
		"RE_CHAIN_COLLISION_CAPSULE_START",
		"RE_CHAIN_COLLISION_CAPSULE_END",
		"RE_CHAIN_COLLISION_PLANE",
		"RE_CHAIN_COLLISION_BOX"]
	for obj in bpy.data.objects:
		if obj.get("TYPE",None) in collisionTypes:
			obj.show_name = self.showCollisionNames
def update_DrawNodesThroughObjects(self, context):
	for obj in bpy.data.objects:
		if obj.get("TYPE",None) == "RE_CHAIN_NODE" or obj.get("TYPE",None) == "RE_CHAIN_NODE_FRAME":
			obj.show_in_front = self.drawNodesThroughObjects
def update_DrawChainGroupsThroughObjects(self, context):
	for obj in bpy.data.objects:
		if obj.get("TYPE",None) == "RE_CHAIN_CHAINGROUP":
			obj.show_in_front = self.drawChainGroupsThroughObjects
				
def update_DrawConesThroughObjects(self, context):
	for obj in bpy.data.objects:
		if obj.get("TYPE",None) == "RE_CHAIN_NODE_FRAME_HELPER":
			obj.show_in_front = self.drawConesThroughObjects

def update_DrawCollisionsThroughObjects(self, context):
	collisionTypes = [
		"RE_CHAIN_COLLISION_SINGLE",
		#"RE_CHAIN_COLLISION_CAPSULE_START",
		#"RE_CHAIN_COLLISION_CAPSULE_END",
		"RE_CHAIN_COLLISION_CAPSULE_ROOT",
		"RE_CHAIN_NODE_CAPSULE",
		"RE_CHAIN_COLLISION_PLANE",
		"RE_CHAIN_COLLISION_BOX",
		]
	for obj in bpy.data.objects:
		if obj.get("TYPE",None) in collisionTypes:
			obj.show_in_front = self.drawCollisionsThroughObjects

def update_DrawCapsuleHandlesThroughObjects(self, context):
	for obj in bpy.data.objects:
		if obj.get("TYPE",None) == "RE_CHAIN_COLLISION_CAPSULE_START" or obj.get("TYPE",None) == "RE_CHAIN_COLLISION_CAPSULE_END":
			obj.show_in_front = self.drawCapsuleHandlesThroughObjects
def update_DrawLinkCollisionsThroughObjects(self, context):
	for obj in bpy.data.objects:
		if obj.get("TYPE",None) == "RE_CHAIN_LINK_COLLISION":
			obj.show_in_front = self.drawLinkCollisionsThroughObjects
def update_CollisionOffset(self, context):
	obj = self.id_data
	if obj.get("TYPE",None) in SHAPE_OBJECT_TYPES:
		return
	if obj.get("TYPE",None) != "RE_CHAIN_COLLISION_CAPSULE_ROOT":
		obj.location = obj.re_chain_chaincollision.collisionOffset# * 100
	else:
		for child in obj.children:
			if child.get("TYPE",None) == "RE_CHAIN_COLLISION_CAPSULE_START":
				child.location = obj.re_chain_chaincollision.collisionOffset# * 100

def update_EndCollisionOffset(self, context):
	obj = self.id_data
	if obj.get("TYPE",None) in SHAPE_OBJECT_TYPES:
		return
	if obj.get("TYPE",None) != "RE_CHAIN_COLLISION_CAPSULE_ROOT" and obj.get("TYPE",None) != "RE_CHAIN_COLLISION_SINGLE":
		obj.location = obj.re_chain_chaincollision.endCollisionOffset# * 100
	else:
		for child in obj.children:
			if child.get("TYPE",None) == "RE_CHAIN_COLLISION_CAPSULE_END":
				child.location = obj.re_chain_chaincollision.endCollisionOffset# * 100

def update_ChainGroupA(self, context):
	obj = self.id_data
	if type(obj).__name__ == "Object":#Check if it's an object to prevent issues with clipboard 
		if obj.get("TYPE",None) == "RE_CHAIN_LINK":
			oldName = obj.name
			linkIndex = 0
			if "LINK_" in oldName:
				num = oldName.split("LINK_")[1].split(" -",1)[0]
				if num.isdigit():
					linkIndex = int(num)
			shortNameA = "INVALID"
			shortNameB = "INVALID"
			if obj.re_chain_chainlink.chainGroupBObject in bpy.data.objects and bpy.data.objects[obj.re_chain_chainlink.chainGroupBObject].get("TYPE") == "RE_CHAIN_CHAINGROUP":
				groupBObj = bpy.data.objects[obj.re_chain_chainlink.chainGroupBObject]
				shortNameB = groupBObj.name.replace("CHAIN_GROUP_","")
			if obj.re_chain_chainlink.chainGroupAObject in bpy.data.objects and bpy.data.objects[obj.re_chain_chainlink.chainGroupAObject].get("TYPE") == "RE_CHAIN_CHAINGROUP":
				groupAObj = bpy.data.objects[obj.re_chain_chainlink.chainGroupAObject]
				shortNameA = groupAObj.name.replace("CHAIN_GROUP_","")
				nodeObj = None
				for childObj in groupAObj.children:
					if childObj.get("TYPE") == "RE_CHAIN_NODE":
						nodeObj = childObj
						break
				if nodeObj != None:
					if "REChainGeometryNodes" in obj.modifiers:
						if bpy.app.version < (4,0,0):
							obj.modifiers["REChainGeometryNodes"]["Input_0"] = nodeObj
						else:
							obj.modifiers["REChainGeometryNodes"]["Socket_0"] = nodeObj
						obj.modifiers["REChainGeometryNodes"].node_group.interface_update(context)
			obj.name = f"LINK_{str(linkIndex).zfill(2)} - {shortNameA} > {shortNameB}"
			updateLinkDrawing(obj)
def update_ChainGroupB(self, context):
	obj = self.id_data
	if type(obj).__name__ == "Object":#Check if it's an object to prevent issues with clipboard 
		if obj.get("TYPE",None) == "RE_CHAIN_LINK":
			oldName = obj.name
			linkIndex = 0
			if "LINK_" in oldName:
				num = oldName.split("LINK_")[1].split(" -",1)[0]
				if num.isdigit():
					linkIndex = int(num)
			shortNameA = "INVALID"
			shortNameB = "INVALID"
			if obj.re_chain_chainlink.chainGroupBObject in bpy.data.objects and bpy.data.objects[obj.re_chain_chainlink.chainGroupBObject].get("TYPE") == "RE_CHAIN_CHAINGROUP":
				groupBObj = bpy.data.objects[obj.re_chain_chainlink.chainGroupBObject]
				shortNameB = groupBObj.name.replace("CHAIN_GROUP_","")
				nodeObj = None
				for childObj in groupBObj.children:
					if childObj.get("TYPE") == "RE_CHAIN_NODE":
						nodeObj = childObj
						break
				if nodeObj != None:
					if "REChainGeometryNodes" in obj.modifiers:
						if bpy.app.version < (4,0,0):
							obj.modifiers["REChainGeometryNodes"]["Input_1"] = nodeObj
						else:
							obj.modifiers["REChainGeometryNodes"]["Socket_1"] = nodeObj
						obj.modifiers["REChainGeometryNodes"].node_group.interface_update(context)
			if obj.re_chain_chainlink.chainGroupAObject in bpy.data.objects and bpy.data.objects[obj.re_chain_chainlink.chainGroupAObject].get("TYPE") == "RE_CHAIN_CHAINGROUP":
				groupAObj = bpy.data.objects[obj.re_chain_chainlink.chainGroupAObject]
				shortNameA = groupAObj.name.replace("CHAIN_GROUP_","")
				
			obj.name = f"LINK_{str(linkIndex).zfill(2)} - {shortNameA} > {shortNameB}"
			updateLinkDrawing(obj)
			
#The Group Default Attribute switches the link collisions read: (bit, attribute flag name in re_chain_names.FLAG_NAMES)
LINK_COLLISION_FLAGS = ((0x10000, "CollisionCharacter"), (0x20, "CollisionModel"), (0x80, "CollisionCollider"))

def chainGroupNodeList(groupObj):
	"""A chain group's node objects from the root, as the link code walks them."""
	nodeList = []
	if groupObj != None and groupObj.get("TYPE") == "RE_CHAIN_CHAINGROUP" and len(groupObj.children) > 0:
		currentNode = groupObj.children[0]
		nodeList = [currentNode]
		hasChildNode = True
		while hasChildNode:
			hasChildNode = False
			for child in currentNode.children:
				if child.get("TYPE",None) == "RE_CHAIN_NODE":
					nodeList.append(child)
					currentNode = child
					hasChildNode = True
					break
	return nodeList

def linkCollisionNodePairs(chainLinkObj):
	"""(node A, node B) of each straight pair, in the order MH Wilds builds them: counted from the root after
	Skip Group A / B (Link Mode 0) or from the tip (Link Mode 1, the skips taken off the tip); no link at all for
	Link Mode 2 and up. As many pairs as the shorter group has after its skip; the exported Node Count (the
	number of link collisions) caps them further."""
	link = chainLinkObj.re_chain_chainlink
	nodesA = chainGroupNodeList(bpy.data.objects.get(link.chainGroupAObject))
	nodesB = chainGroupNodeList(bpy.data.objects.get(link.chainGroupBObject))
	if link.linkMode not in ("0","1"):
		return []
	na, nb = len(nodesA) - link.skipGroupA, len(nodesB) - link.skipGroupB
	pairs = []
	for j in range(max(0,min(na,nb))):
		if link.linkMode == "1":
			ia, ib = na - 1 - j, nb - 1 - j
		else:
			ia, ib = link.skipGroupA + j, link.skipGroupB + j
		if 0 <= ia < len(nodesA) and 0 <= ib < len(nodesB):
			pairs.append((nodesA[ia],nodesB[ib]))
	return pairs

def linkNodePairs(chainLinkObj):
	"""(node A, node B, diagonal) of every pair MH Wilds links. j runs over n pairs: as many as the shorter group
	has after its skip, capped by the exported Node Count (the number of link collisions) when there are any.
	Connection Flags 0x1 links A[j] - B[j]; 0x2 links A[j] - B[j+1] and 0x4 links A[j+1] - B[j], both counted the
	same way as the straight pair (from the tip in Link Mode 1) and only for j below n - 1."""
	link = chainLinkObj.re_chain_chainlink
	if link.linkMode not in ("0","1"):
		return []
	nodesA = chainGroupNodeList(bpy.data.objects.get(link.chainGroupAObject))
	nodesB = chainGroupNodeList(bpy.data.objects.get(link.chainGroupBObject))
	na, nb = len(nodesA) - link.skipGroupA, len(nodesB) - link.skipGroupB
	n = max(0,min(na,nb))
	colCount = len(linkCollisionObjects(chainLinkObj))
	if colCount:
		n = min(n,colCount)
	def index(j, offsetA, offsetB):
		if link.linkMode == "1":
			return na - 1 - j - offsetA, nb - 1 - j - offsetB
		return link.skipGroupA + j + offsetA, link.skipGroupB + j + offsetB
	flags = link.connectFlagBits
	pairs = []
	for j in range(n):
		wanted = [((0,0),False)] if flags & 0x1 else []
		if j < n - 1:
			if flags & 0x2:
				wanted.append(((0,1),True))
			if flags & 0x4:
				wanted.append(((1,0),True))
		for (offsetA, offsetB), diagonal in wanted:
			ia, ib = index(j, offsetA, offsetB)
			if 0 <= ia < len(nodesA) and 0 <= ib < len(nodesB):
				pairs.append((nodesA[ia],nodesB[ib],diagonal))
	return pairs

def updateLinkDrawing(chainLinkObj):
	"""Draw every pair the link builds on the link object, in its own tree (named after the link)."""
	from .re_chain_geoNodes import buildLinkPairsGeoNodeTree
	modifier = chainLinkObj.modifiers.get("REChainGeometryNodes")
	if modifier == None:
		modifier = chainLinkObj.modifiers.new(name="REChainGeometryNodes",type='NODES')
	tree = modifier.node_group
	if tree == None or not tree.get("reChainLinkPairs") or tree.users > 1:
		tree = bpy.data.node_groups.new(type="GeometryNodeTree",name="ChainLinkPairs - " + chainLinkObj.name)
		tree["reChainLinkPairs"] = True
		modifier.node_group = tree
	buildLinkPairsGeoNodeTree(tree,linkNodePairs(chainLinkObj))

def linkCollisionObjects(chainLinkObj):
	return sorted([child for child in chainLinkObj.children if child.get("TYPE") == "RE_CHAIN_LINK_COLLISION"],key = lambda item: item.name)

def retargetLinkCollisions(chainLinkObj,context = None):
	"""Point each link collision at its pair's two nodes (it is drawn as a sphere at their midpoint) and give it
	the current drawing."""
	from .re_chain_geoNodes import getLinkColGeoNodeTree
	pairs = linkCollisionNodePairs(chainLinkObj)
	nodeGroup = getLinkColGeoNodeTree()
	keys = ("Input_0","Input_1","Input_2") if bpy.app.version < (4,0,0) else ("Socket_0","Socket_1","Socket_2")
	for index,colObj in enumerate(linkCollisionObjects(chainLinkObj)):
		modifier = colObj.modifiers.get("REChainGeometryNodes")
		if modifier == None:
			continue
		if modifier.node_group != nodeGroup:
			modifier.node_group = nodeGroup
		objA, objB = pairs[index] if index < len(pairs) else (None,None)
		modifier[keys[0]] = objA
		modifier[keys[1]] = objB
		modifier[keys[2]] = colObj.re_chain_chainlink_collision.collisionRadius
	nodeGroup.interface_update(context or bpy.context)
	updateLinkDrawing(chainLinkObj)

def groupDefaultAttrUses(settingObj):
	"""What reads this setting's Group Default Attribute: the groups with Collision from Setting that use the setting
	(its child groups, or groups without a setting when it is the Default one), and in MH Wilds the link collisions
	when it is the setting the header's Default Setting Index picks. Returns (group count, used by the links)."""
	collection = getOwningChainCollection(settingObj)
	if collection == None:
		return 0, False
	objects = collection.all_objects
	isDefault = settingObj.re_chain_chainsettings.settingsAttrFlags & 0x1
	groups = 0
	for obj in objects:
		if obj.get("TYPE",None) == "RE_CHAIN_CHAINGROUP" and obj.re_chain_chaingroup.attrFlags & 0x8:
			parentSetting = obj.parent if obj.parent != None and obj.parent.get("TYPE",None) == "RE_CHAIN_CHAINSETTINGS" else None
			if parentSetting == settingObj or (parentSetting == None and isDefault):
				groups += 1
	links = False
	headers = [obj for obj in objects if obj.get("TYPE",None) == "RE_CHAIN_HEADER"]
	if headers and any(obj.get("TYPE",None) == "RE_CHAIN_LINK" for obj in objects):
		links = defaultSettingObj(headers[0].re_chain_header,settingsInFileOrder(objects)) == settingObj
	return groups, links

def settingsInFileOrder(objects):
	"""The chain settings in the order export writes them: by ID (then name, as export sorts before it)."""
	settings = [obj for obj in objects if obj.get("TYPE",None) == "RE_CHAIN_CHAINSETTINGS"]
	return sorted(settings,key = lambda item: (item.re_chain_chainsettings.id,item.name))

def resolveDefaultSettingIdx(index,settingIDs):
	"""For a header from before the Default Setting was kept by ID: the index export writes, given the setting IDs in file
	order. An index past the last setting crashes the game, so it moves to the setting with that ID (where settings are
	numbered from 0, a file split off from another keeps pointing at the same setting), or to the first one."""
	if 0 <= index < len(settingIDs):
		return index
	return settingIDs.index(index) if index in settingIDs else 0

def defaultSettingIndex(header,settingIDs):
	"""The header's Default Setting as an index into settingIDs (file order); None when no setting has its ID any more."""
	if header.defaultSettingID >= 0:
		return settingIDs.index(header.defaultSettingID) if header.defaultSettingID in settingIDs else None
	return resolveDefaultSettingIdx(header.defaultSettingIdx,settingIDs)

def defaultSettingObj(header,settings):
	"""The chain settings object the header's Default Setting picks, from settings in file order, or None."""
	index = defaultSettingIndex(header,[obj.re_chain_chainsettings.id for obj in settings])
	return settings[index] if index is not None and index < len(settings) else None

def headerSettings(header):
	"""The chain settings in the header's collection, in file order (none for the clipboard's header)."""
	headerObj = header.id_data
	if type(headerObj).__name__ != "Object":
		return []
	collection = getOwningChainCollection(headerObj)
	if collection == None:
		collection = headerObj.users_collection[0] if headerObj.users_collection else None
	return settingsInFileOrder(collection.all_objects) if collection != None else []

#Blender needs the strings a dynamic enum returns to stay alive
DEFAULT_SETTING_ITEMS = []

def getDefaultSettingItems(self, context):
	#Each item's number is the setting's ID, so the choice follows the setting whatever its place in the file
	DEFAULT_SETTING_ITEMS.clear()
	seen = set()
	for obj in headerSettings(self):
		settingID = obj.re_chain_chainsettings.id
		if settingID not in seen:
			seen.add(settingID)
			DEFAULT_SETTING_ITEMS.append((str(settingID),f"{obj.name} (ID {settingID})","",settingID))
	if self.defaultSettingID >= 0 and self.defaultSettingID not in seen:
		DEFAULT_SETTING_ITEMS.append((str(self.defaultSettingID),f"ID {self.defaultSettingID} (no such setting)","",self.defaultSettingID))
	if not DEFAULT_SETTING_ITEMS:
		DEFAULT_SETTING_ITEMS.append(("NONE","None","",-1))
	return DEFAULT_SETTING_ITEMS

def getDefaultSetting(self):
	if self.defaultSettingID >= 0:
		return self.defaultSettingID
	#Before the ID was kept: the setting export picks from the index
	obj = defaultSettingObj(self,headerSettings(self))
	return obj.re_chain_chainsettings.id if obj is not None else -1

def setDefaultSetting(self, value):
	if value >= 0:
		self.defaultSettingID = value

def linkCollisionSetting(chainLinkObj):
	"""The chain setting whose Group Default Attribute switches link collision on: MH Wilds takes the setting the
	header's Default Setting picks."""
	collection = getOwningChainCollection(chainLinkObj)
	if collection != None:
		headers = [obj for obj in collection.all_objects if obj.get("TYPE",None) == "RE_CHAIN_HEADER"]
		if headers:
			return headers[0], defaultSettingObj(headers[0].re_chain_header,settingsInFileOrder(collection.all_objects))
	return None, None

#Link Mode items: the names, or the original ones with the add-on preference (see re_chain_names). Kept at module level:
#Blender needs the strings a dynamic enum returns to stay alive
LINK_MODE_DESCRIPTIONS = {"0":"Node j of each group counted from the root, after Skip Group A / B",
	"1":"Node j of each group counted from the tip (the skips come off the tip)",
	"2":"MH Wilds builds no link for mode 2 and up"}
LINK_MODE_ITEMS = {legacy:[(value,legacyName if legacy else name,LINK_MODE_DESCRIPTIONS[value],index) for index,(value,name,legacyName) in enumerate(LINK_MODE_NAMES)] for legacy in (False,True)}

def getLinkModes(self, context):
	return LINK_MODE_ITEMS[useLegacyNames()]

def update_LinkCollisionTargets(self, context):
	obj = self.id_data
	if type(obj).__name__ == "Object" and obj.get("TYPE",None) == "RE_CHAIN_LINK":#Not the clipboard
		retargetLinkCollisions(obj,context)

def update_ChainLinkCollisionRadius(self, context):
	obj = self.id_data
	if type(obj).__name__ == "Object":#Check if it's an object to prevent issues with clipboard 
		if obj.get("TYPE",None) == "RE_CHAIN_LINK_COLLISION":
			if "REChainGeometryNodes" in obj.modifiers:
				if bpy.app.version < (4,0,0):
					obj.modifiers["REChainGeometryNodes"]["Input_2"] = obj.re_chain_chainlink_collision.collisionRadius
				else:
					obj.modifiers["REChainGeometryNodes"]["Socket_2"] = obj.re_chain_chainlink_collision.collisionRadius
				obj.modifiers["REChainGeometryNodes"].node_group.interface_update(context)

def update_hideLastNodeAngleLimit(self, context):
	for obj in bpy.data.objects:
		if obj.get("TYPE",None) == "RE_CHAIN_NODE_FRAME_HELPER" and obj.get("isLastNode"):
			obj.hide_viewport = self.hideLastNodeAngleLimit

def isCLSPCollection(collection):
	return collection != None and (collection.get("~TYPE",None) == "RE_CLSP_COLLECTION" or collection.name.endswith(".clsp"))

#Shapes of Create Collision From Bone: a CLSP has five shape kinds, a chain or chain2 file every shape of its enum.
#Each shape keeps its number in both lists, so the choice stays the same shape when the active collection changes.
CHAIN_COLLISION_SHAPE_ITEMS = [
	("SPHERE", "Sphere", "A sphere on the selected bone", 0),
	("CAPSULE", "Capsule", "A capsule between the two selected bones (two bones always make a capsule)", 1),
	("TCAPSULE", "Tapered Capsule", "A capsule between the two selected bones with its own end radius", 2),
	("OBB", "OBB", "A box on the selected bone, drawn as a wire cube. Move and rotate it; its scale is its half extents", 3),
	("PLANE", "Plane", "A plane through the selected bone with its normal along the object's Y. Remove its Child Of constraint for a plane on the chain's owner", 4),
	("LINESPHERE", "Line Sphere", "Drawn as a sphere on the selected bone. MH Wilds does not support this shape: it never collides", 5),
	("LERPSPHERE", "Lerp Sphere", "Drawn as a sphere on the selected bone. MH Wilds does not support this shape: it never collides", 6),
	]
CLSP_COLLISION_SHAPE_ITEMS = CHAIN_COLLISION_SHAPE_ITEMS[:3] + [
	("OBB", "Box (OBB)", "A box on the selected bone, drawn as a wire cube. Move and rotate it; its scale is its half extents", 3),
	("PLANE", "Plane", "A plane through the selected bone with its normal along the object's Z. Remove its Child Of constraint for a plane on the armature object itself", 4),
	]
def getCollisionShapeItems(self, context):
	return CLSP_COLLISION_SHAPE_ITEMS if isCLSPCollection(self.chainCollection) else CHAIN_COLLISION_SHAPE_ITEMS
def update_chainCollection(self, context):
	if self.collisionShape == "":#A chain-only shape while a .clsp collection is active
		self.collisionShape = "SPHERE"

class chainToolPanelPropertyGroup(bpy.types.PropertyGroup):
	
	def getChainGroupPresets(self,context):
		return reloadPresets("ChainGroup")
	
	def getChainSettingsPresets(self,context):
		return reloadPresets("ChainSettings")
	
	def getChainNodePresets(self,context):
		return reloadPresets("ChainNode")
	
	def getWindSettingsPresets(self,context):
		return reloadPresets("WindSettings")

	def getChainPresets(self,context):
		return reloadPresets("Chain") + reloadPresets("ChainPresets")
	
	collisionShape: EnumProperty(
		name="",
		description="Set collision shape to be used by Create Collision From Bone button. A .clsp collection offers the five CLSP shapes",
		items=getCollisionShapeItems
		)
	
	chainSettingsPresets: EnumProperty(
		name="",
		description="Set preset to be used by Apply Chain Settings Preset button",
		items= getChainSettingsPresets
		)
	chainPresets: EnumProperty(
		name="",
		description="Set preset to be used by Apply Chain Preset button",
		items=getChainPresets
		)
	chainGroupPresets: EnumProperty(
		name="",
		description="Set preset to be used by Apply Chain Group Preset button",
		items=getChainGroupPresets
		)
	chainNodePresets: EnumProperty(
		name="",
		description="Set preset to be used by Apply Chain Node Preset button",
		items=getChainNodePresets
		)
	applyPresetToChildNodes: BoolProperty(
		name="Apply to Child Nodes",
		description="Apply chain node preset to all nodes that are a child of the selected node",
		default = False
		)
	chainWindSettingsPresets: EnumProperty(
		name="",
		description="Set preset to be used by Apply Wind Settings Preset button",
		items=getWindSettingsPresets
		)
	showNodeNames: BoolProperty(
		name="Show Node Names",
		description="Show Node Names in 3D View",
		default = True,
		update = update_NodeNameVis
		)
	drawNodesThroughObjects: BoolProperty(
		name="Draw Nodes Through Objects",
		description="Make all chain node and frame objects render through any objects in front of them",
		default = True,
		update = update_DrawNodesThroughObjects
		)
	drawChainGroupsThroughObjects: BoolProperty(
		name="Draw Groups Through Objects",
		description="Make all chain group objects render through any objects in front of them",
		default = True,
		update = update_DrawChainGroupsThroughObjects
		)
	showCollisionNames: BoolProperty(
		name="Show Collision Names",
		description="Show Collision Names in 3D View",
		default = True,
		update = update_CollisionNameVis
		)
	drawCollisionsThroughObjects: BoolProperty(
		name="Draw Collisions Through Objects",
		description="Make all collision objects render through any objects in front of them",
		default = False,
		update = update_DrawCollisionsThroughObjects
		)
	drawLinkCollisionsThroughObjects: BoolProperty(
		name="Draw Link Collisions Through Objects",
		description="Make all chain link collisions render through any objects in front of them",
		default = True,
		update = update_DrawLinkCollisionsThroughObjects
		)
	drawCapsuleHandlesThroughObjects: BoolProperty(
		name="Draw Handles Through Objects",
		description="Make all capsule handle objects render through any objects in front of them",
		default = True,
		update = update_DrawCapsuleHandlesThroughObjects
		)
	showAngleLimitCones: BoolProperty(
		name="Show Cones",
		description="Show Angle Limit Cones in 3D View",
		default = True,
		update = update_angleLimitConeVis
		)
	drawConesThroughObjects: BoolProperty(
		name="Draw Cones Through Objects",
		description="Make all angle limit cones render through any objects in front of them",
		default = True,
		update = update_DrawConesThroughObjects
		)
	angleLimitDisplaySize: FloatProperty(
		name="Angle Limit Size",
		description="Set the display size of node angle limits",
		default = 0.04,
		soft_min = 0.0,
		soft_max = .4,
		precision = 3,
		step = .005,
		update = update_angleLimitSize
		)
	
	coneDisplaySize: FloatProperty(
		name="Cone Size",
		description="Set the display size of node angle limit cones",
		default = 0.004,
		soft_min = 0.0,
		soft_max = .2,
		precision = 3,
		step = .005,
		update = update_coneSize
		)
	groupDisplaySize: FloatProperty(
		name="Group Size",
		description="Set the thickness of chain group lines",
		default = 0.006,
		soft_min = 0.0,
		soft_max = .2,
		precision = 3,
		step = .005,
		update = update_groupSize
		)
	experimentalPoseModeOptions: BoolProperty(
		name="Enable Experimental Features",
		description="READ THIS BEFORE ENABLING.\n\nThis button allows for chains to be created from selected bones only.\n\nWith this, you can have multiple chains starting from the same bone and have chains attached to chains.\n\nYou have to select every chain bone in order from top to bottom when creating a new chain.\n\nThere is no error checking on this, if you make a mistake, it will cause issues with the chain.\n\nThis option also enables the ability to create a collision capsule on a single bone.\n\nThese changes are not fully tested and may have issues",
		default = False,
		update = update_chainFromBoneName
		)
	chainFromBoneLabelName: StringProperty(
		name="chainFromBoneLabelName",
		default = "Create Chain From Bone",
		
		)
	"""
	chainCollection: bpy.props.StringProperty(
		name="",
		description = "Set the collection containing the chain file to edit.\nHint: Chain collections are orange.\nYou can create a new chain collection by pressing the \"Create Chain Header\" button.\nThis can also be set to a .clsp collection to create collisions for .clsp files",
		
		)
	"""
	chainCollection: bpy.props.PointerProperty(
		name="",
		description = "Set the collection containing the chain file to edit.\nHint: Chain collections are orange.\nYou can create a new chain collection by pressing the \"Create Chain Header\" button.\nThis can also be set to a .clsp collection to create collisions for .clsp files",
		type=bpy.types.Collection,
		poll = filterChainCollection,
		update = update_chainCollection
		)
	chainSetting: bpy.props.PointerProperty(
		name="",
		description = "Select the chain setting to use for a newly created chain group. You can create a new chain setting by pressing the + button",
		type=bpy.types.Object,
		poll = filterChainSetting
		)
	chainFileType: EnumProperty(
		name="Type",
		description="Chain File Type\nThis determines what fields are usable on chain objects",
		items=[("chain", "Chain", "Old chain file format, use for anything older than MH Wilds/Dead Rising"),
			   ("chain2", "Chain2", "New chain file format, use for MH Wilds/Dead Rising and newer"),
			   ]
		)
	collisionColor: bpy.props.FloatVectorProperty(
        name="Collision Color",
        subtype='COLOR',
        size=4,
        min=0.0,
        max=1.0,
		default = (0.003,0.426,0.8,0.3),
		update = update_collisionColor
    )
	chainLinkColor: bpy.props.FloatVectorProperty(
        name="Chain Link Color",
        subtype='COLOR',
        size=4,
        min=0.0,
        max=1.0,
		default = (0.0,0.8,0.02,0.40),
		update = update_chainLinkColor
    )
	chainLinkCollisionColor: bpy.props.FloatVectorProperty(
        name="Link Collision Color",
        subtype='COLOR',
        size=4,
        min=0.0,
        max=1.0,
		default = (0.8,0.0,0.02,0.40),
		update = update_chainLinkCollisionColor
    )
	coneColor: bpy.props.FloatVectorProperty(
        name="Angle Limit Color",
        subtype='COLOR',
        size=4,
        min=0.0,
        max=1.0,
		default = (0.8,0.6,0.0,0.4),
		update = update_coneColor
    )
	coneSubGroupColor: bpy.props.FloatVectorProperty(
        name="Sub Group Color",
        subtype='COLOR',
        size=4,
        min=0.0,
        max=1.0,
		default = (0.5,0.0,0.8,0.4),
		update = update_coneSubGroupColor
    )
	chainGroupColor: bpy.props.FloatVectorProperty(
        name="Chain Group Color",
        subtype='COLOR',
        size=4,
        min=0.0,
        max=1.0,
		default = (0.8,0.3,0.0,0.47),
		update = update_chainGroupColor
    )
	showRelationLines: BoolProperty(
		name="Show Relation Lines",
		description="Show dotted lines indicating object parents. Recommended to disable since they can be very obtrusive with many objects.\nNote that this affects all objects, not just chain objects",
		default = True,
		update = update_RelationLinesVis,
	)
	hideLastNodeAngleLimit: BoolProperty(
		name="Hide Last Node Cone",
		description="Hides the last chain node's angle limit cone. This is because the last node is typically unused and has a dummy rotation value",
		default = True,
		update = update_hideLastNodeAngleLimit,
	)
	highlightInteractions: BoolProperty(
		name="Highlight Interactions",
		description="In Object Mode, outline what the selection collides with: the collisions of a selected chain group, sub group, node or link, or the chain groups and links a selected collision is hit by. Orange: internal collisions (the chain's own, by Collision Filter Flags). Blue: external colliders (the Reference Colliders, by the CLSP Flags mask; chain2 and chain version 55 and above). The Chain Collisions and Scene Colliders switches of the group, or of its setting with Collision from Setting, are taken into account. In chain2, Collision Group also outlines the other groups the nodes collide with, and a collision's Min Exe Order is taken into account",
		default = True,
	)
	highlightOpacity: FloatProperty(
		name="Highlight Opacity",
		description="Opacity of the interaction outlines. Parts behind other geometry are drawn fainter",
		default = 0.4,
		min = 0.0,
		max = 1.0,
		subtype = "FACTOR",
		update = lambda self, context: [area.tag_redraw() for area in context.screen.areas if area.type == "VIEW_3D"] if context.screen else None,
	)
	referenceColliderCollection: bpy.props.PointerProperty(
		name="Reference Colliders",
		description="The chain, chain2 or clsp collection whose collisions act as external colliders (a CLSP in the game). Empty: the chain's own collisions are the external ones, as with most pfbs, which set the chain to collide with external colliders only. Set to another collection, the chain's own collisions become internal ones",
		type=bpy.types.Collection,
		poll = filterChainCollection,
	)
#Enums whose file value may be one the game's enum does not list: the stored value is listed as a number. The strings are
#kept at module level, as Blender needs the strings a dynamic enum returns to stay alive
UNLISTED_ITEMS = {}
def withUnlisted(items,stored):
	if any(item[3] == stored for item in items):
		return items
	if stored not in UNLISTED_ITEMS:
		UNLISTED_ITEMS[stored] = (str(stored), f"{stored} (not in the game's enum)", "A value from the file that the game's enum does not list, kept as it is", stored)
	return items + [UNLISTED_ITEMS[stored]]

HIGH_FPS_CALCULATE_MODES = [("0", "HighFpsCalculateMode_Default", "", 0),
	("1", "HighFpsCalculateMode_LimitedVariableStepTime", "", 1),
	("2", "HighFpsCalculateMode_VariableStepTime", "", 2)]
def getHighFpsCalculateModes(self, context):
	return withUnlisted(HIGH_FPS_CALCULATE_MODES, self.get("highFpsCalculateMode",0) if self is not None else 0)

WIND_DIRECTIONS = [("0", "WindDirection_Global", "", 0), ("1", "WindDirection_Local", "", 1)]
def getWindDirections(self, context):
	#RE9 files have 2
	return withUnlisted(WIND_DIRECTIONS, self.get("windDirection",1) if self is not None else 1)

class chainHeaderPropertyGroup(bpy.types.PropertyGroup):

	'''version: IntProperty(
		name = "Chain Version",
		description="Chain Version",#TODO Add description
		#default = 35,
		)'''
	"""
	version: EnumProperty(
		name = "Chain Version",
		description="Chain Version",#TODO Add description
		items=[ ("21", ".21 (RE2R, DMC5)", ""),
				("24", ".24 (RE3R, Resistance)", ""),
				("35", ".35 (MHRise)", ""),
				("39", ".39 (RE8)", ""),
				("46", ".46 (Ray Tracing RE2,3,7)", ""),
				("48", ".48 (MHRise Sunbreak)", ""),
				("52", ".52 (Street Fighter 6 Beta)", ""),
				("53", ".53 (RE4)", ""),
				("54", ".54 (Dragon's Dogma 2')", ""),
				("44", ".44 (RE:Verse)", ""),
			   ]
		)
	"""
	errFlagBits: IntProperty(
		name="Error Flags",
		description="Bit flags; use the button to tick them. Their effect is unknown",
		default = 0,
		min = 0,
		max = 2147483647,
		)
	masterSize: IntProperty(
		name = "Master Size",
		description="Do not change unless you know what you're doing",
		default = 0,
		)
	rotationOrder: IntProperty(
		name="Last Exe Order",
		description="The groups step in batches by their Exe Order, from 0 up to this value; a group whose Exe Order is higher never steps. Usually 0 to 6. In chain (not chain2) files this is the rotation order",
		default = 0,
		min = 0,
		max = 255,
		)
	defaultSettingIdx: IntProperty(
		name = "Default Setting Index",
		description="Replaced by Default Setting",
		default = 0,
		min = 0,
		max = 255,
		)
	defaultSettingID: IntProperty(
		name = "Default Setting ID",
		description="The ID of the Default Setting. -1 is not set",
		default = -1,
		min = -1,
		)
	defaultSetting: EnumProperty(
		name = "Default Setting",
		description="The chain setting whose Group Default Attribute switches the link collisions on. It stays the same setting when settings are added, removed or moved to another file. The setting that groups whose setting ID matches none fall back to is the one marked Default in its Setting Attribute Flags, not this one",
		items = getDefaultSettingItems,
		get = getDefaultSetting,
		set = setDefaultSetting,
		)
	calculateMode: EnumProperty(
		name="Calculate Mode",
		description="Used only when the prefab's CalculateMode is 0: 1 one substep a frame; 2 and 3 two substeps when the frame is long against the step frame, 2 colliding on the last substep only. Usually 3",
		items=[ ("0", "CalculateMode_Default", ""),
				("1", "CalculateMode_Performance", ""),
				("2", "CalculateMode_Balance", ""),
				("3", "CalculateMode_Quality", ""),
			   ],
		default = "1",
		)
	chainAttrFlags: IntProperty(
		name="Chain Attribute Flags",
		description="Bit flags; use the button to tick them: Model Collision Preset, the alternative restart iteration count, and the wind gate of that restart",
		default = 0,
		min = 0,
		)
	parameterFlag: IntProperty(
		name="Chain Parameter Flags",
		description="Bit flags; use the button to tick them. Their effect is unknown",
		default = 0,
		min = 0,
		max = 2147483647,
		)
	calculateStepTime: FloatProperty(
		name = "Calculate Step Frame",
		description = "The step length in frames, not seconds: every per-step factor is converted by rate = framerate / this",#TODO Add description
		default = 1.0,
		)
	modelCollisionSearch: IntProperty(
		name="Model Collision Search",
		description="Model Collision Search",#TODO Add description
		default = 0,
		min = 0,
		max = 255,
		)
	legacyVersion: EnumProperty(
		name="Legacy Version",
		description="Apply Data to attribute.",
		items=[ ("0", "LegacyVersion_Latest", ""),
				("1", "LegacyVersion_Legacy1", ""),
			  ]
		)
	collisionFilterHitBits0: IntProperty(
		name="Collision Hit Flag 0",
		description="Bit flags; use the button to tick them. Their effect is unknown. Usually 110 (Self, Model, Collider, Group and VGround)",
		default = 0,
		min = 0,
		max = 255,
		)
	collisionFilterHitBits1: IntProperty(
		name="Collision Hit Flag 1",
		description="Bit flags; use the button to tick them. Their effect is unknown. Usually 110 (Self, Model, Collider, Group and VGround)",
		default = 0,
		min = 0,
		max = 255,
		)
	collisionFilterHitBits2: IntProperty(
		name="Collision Hit Flag 2",
		description="Bit flags; use the button to tick them. Their effect is unknown. Usually 110 (Self, Model, Collider, Group and VGround)",
		default = 0,
		min = 0,
		max = 255,
		)
	collisionFilterHitBits3: IntProperty(
		name="Collision Hit Flag 3",
		description="Bit flags; use the button to tick them. Their effect is unknown. Usually 110 (Self, Model, Collider, Group and VGround)",
		default = 0,
		min = 0,
		max = 255,
		)
	collisionFilterHitBits4: IntProperty(
		name="Collision Hit Flag 4",
		description="Bit flags; use the button to tick them. Their effect is unknown. Usually 110 (Self, Model, Collider, Group and VGround)",
		default = 0,
		min = 0,
		max = 255,
		)
	collisionFilterHitBits5: IntProperty(
		name="Collision Hit Flag 5",
		description="Bit flags; use the button to tick them. Their effect is unknown. Usually 110 (Self, Model, Collider, Group and VGround)",
		default = 0,
		min = 0,
		max = 255,
		)
	collisionFilterHitBits6: IntProperty(
		name="Collision Hit Flag 6",
		description="Bit flags; use the button to tick them. Their effect is unknown. Usually 110 (Self, Model, Collider, Group and VGround)",
		default = 0,
		min = 0,
		max = 255,
		)
	collisionFilterHitBits7: IntProperty(
		name="Collision Hit Flag 7",
		description="Bit flags; use the button to tick them. Their effect is unknown. Usually 110 (Self, Model, Collider, Group and VGround)",
		default = 0,
		min = 0,
		max = 255,
		)
	#chain2
	restartDampingHoldIterations: IntProperty(
		name="Restart Damping Hold Iterations",
		description="How many restart iterations run with the damping held at 1.0. No name in the game; this is not High FPS Calculate Mode",
		default = 1,
		min = 0,
		max = 65535

		)

	restartIterationsAlt: IntProperty(
		name="Alternative Restart Iterations",
		description="The restart iteration count used when Chain Attribute Flags has Alternative Restart Iterations ticked. No name in the game",
		default = 0,
		min = 0,
		max = 65535,
		)
	freeLinkJoint: IntProperty(
		name="Free Link Joint",
		description="Non-zero builds the rest frames from world matrices and turns off the groups' extra tail node. Usually 0",
		default = 0,
		min = 0,
		max = 255,
		)
	taperedCollideMethod: IntProperty(
		name="Tapered Collide Method",
		description="Its effect is unknown",
		default = 0,
		min = 0,
		max = 255,
		)
	highFpsCalculateMode: EnumProperty(
		name="High FPS Calculate Mode",
		description="How the steps follow a frame rate above the step frame. Limited Variable Step Time waits until the accumulated time exceeds half a step before stepping. Usually Limited Variable Step Time",
		items=getHighFpsCalculateModes,
		default = 0,
		)
	wilds_unkn2: IntProperty(
		name="Restart Damping Hold",
		description="1 holds the damping at 1.0 for Restart Damping Hold Iterations, then zeroes the velocity. No name in the game",
		default = 0,
		min = 0,
		max = 255,
		)
def getChainHeader(ChainHeaderData,targetObject,isChain2 = False):
	#Done manually to be able to account for chain version differences eventually
	targetObject.re_chain_header.errFlagBits = ChainHeaderData.errFlags
	targetObject.re_chain_header.masterSize = ChainHeaderData.masterSize
	targetObject.re_chain_header.rotationOrder = ChainHeaderData.rotationOrder
	targetObject.re_chain_header.defaultSettingIdx = ChainHeaderData.defaultSettingIdx
	targetObject.re_chain_header.calculateMode = str(ChainHeaderData.calculateMode)
	targetObject.re_chain_header.chainAttrFlags = ChainHeaderData.chainAttrFlags
	targetObject.re_chain_header.parameterFlag = ChainHeaderData.parameterFlag
	targetObject.re_chain_header.calculateStepTime = ChainHeaderData.calculateStepTime
	targetObject.re_chain_header.modelCollisionSearch = ChainHeaderData.modelCollisionSearch
	if not isChain2:
		targetObject.re_chain_header.legacyVersion = str(ChainHeaderData.legacyVersion)
	else:
		targetObject.re_chain_header.restartDampingHoldIterations = ChainHeaderData.restartDampingHoldIterations
		targetObject.re_chain_header.restartIterationsAlt = ChainHeaderData.wilds_unkn0
		targetObject.re_chain_header.freeLinkJoint = ChainHeaderData.freeLinkJoint
		targetObject.re_chain_header.taperedCollideMethod = ChainHeaderData.taperedCollideMethod
		#Stored raw: a value outside the enum is listed too
		targetObject.re_chain_header["highFpsCalculateMode"] = ChainHeaderData.highFpsCalculateMode
		targetObject.re_chain_header.wilds_unkn2 = ChainHeaderData.wilds_unkn2
	targetObject.re_chain_header.collisionFilterHitBits0 = ChainHeaderData.collisionFilterHit0
	targetObject.re_chain_header.collisionFilterHitBits1 = ChainHeaderData.collisionFilterHit1
	targetObject.re_chain_header.collisionFilterHitBits2 = ChainHeaderData.collisionFilterHit2
	targetObject.re_chain_header.collisionFilterHitBits3 = ChainHeaderData.collisionFilterHit3
	targetObject.re_chain_header.collisionFilterHitBits4 = ChainHeaderData.collisionFilterHit4
	targetObject.re_chain_header.collisionFilterHitBits5 = ChainHeaderData.collisionFilterHit5
	targetObject.re_chain_header.collisionFilterHitBits6 = ChainHeaderData.collisionFilterHit6
	targetObject.re_chain_header.collisionFilterHitBits7 = ChainHeaderData.collisionFilterHit7


def setChainHeaderData(ChainHeaderData,targetObject,isChain2 = False):
	ChainHeaderData.errFlags = targetObject.re_chain_header.errFlagBits
	ChainHeaderData.masterSize = targetObject.re_chain_header.masterSize 
	ChainHeaderData.rotationOrder = targetObject.re_chain_header.rotationOrder
	ChainHeaderData.defaultSettingIdx = targetObject.re_chain_header.defaultSettingIdx 
	ChainHeaderData.calculateMode = int(targetObject.re_chain_header.calculateMode)
	ChainHeaderData.chainAttrFlags = targetObject.re_chain_header.chainAttrFlags
	ChainHeaderData.parameterFlag = targetObject.re_chain_header.parameterFlag
	ChainHeaderData.calculateStepTime = targetObject.re_chain_header.calculateStepTime
	ChainHeaderData.modelCollisionSearch = int(targetObject.re_chain_header.modelCollisionSearch)
	if not isChain2:
		ChainHeaderData.legacyVersion = int(targetObject.re_chain_header.legacyVersion)
	else:
		ChainHeaderData.restartDampingHoldIterations = targetObject.re_chain_header.restartDampingHoldIterations
		ChainHeaderData.wilds_unkn0 = targetObject.re_chain_header.restartIterationsAlt
		ChainHeaderData.freeLinkJoint = targetObject.re_chain_header.freeLinkJoint
		ChainHeaderData.taperedCollideMethod = targetObject.re_chain_header.taperedCollideMethod
		ChainHeaderData.highFpsCalculateMode = int(targetObject.re_chain_header.highFpsCalculateMode)
		ChainHeaderData.wilds_unkn2 = targetObject.re_chain_header.wilds_unkn2
	ChainHeaderData.collisionFilterHit0 = targetObject.re_chain_header.collisionFilterHitBits0
	ChainHeaderData.collisionFilterHit1 = targetObject.re_chain_header.collisionFilterHitBits1
	ChainHeaderData.collisionFilterHit2 = targetObject.re_chain_header.collisionFilterHitBits2
	ChainHeaderData.collisionFilterHit3 = targetObject.re_chain_header.collisionFilterHitBits3
	ChainHeaderData.collisionFilterHit4 = targetObject.re_chain_header.collisionFilterHitBits4
	ChainHeaderData.collisionFilterHit5 = targetObject.re_chain_header.collisionFilterHitBits5
	ChainHeaderData.collisionFilterHit6 = targetObject.re_chain_header.collisionFilterHitBits6
	ChainHeaderData.collisionFilterHit7 = targetObject.re_chain_header.collisionFilterHitBits7
	

WIND_TYPES = [("0", "WindType_None", "No wind", 0),
			  ("1", "WindType_WindOrSpring", "The wind of the components below", 1),
			  ("2", "WindType_GravityWave", "No wind in MH Wilds, the same as None", 2),
			  ("3", "WindType_WindWave", "No wind in MH Wilds, the same as None", 3)]

def getWindTypes(self, context):
	#MH Wilds (chain2) blows only with Wind Or Spring; Gravity Wave and Wind Wave act as None
	try:
		isChain2 = bpy.context.scene.re_chain_toolpanel.chainFileType == "chain2"
	except Exception:
		isChain2 = False
	if not isChain2:
		return WIND_TYPES
	#Keep a hidden type the object already has (read raw, so this callback is not asked again)
	stored = self.get("windType",3) if self is not None else 3
	return WIND_TYPES[:2] + ([WIND_TYPES[stored]] if stored in (2,3) else [])

class chainWindSettingsPropertyGroup(bpy.types.PropertyGroup):

	id: IntProperty(
		name = "ID",
		description="Set the ID of the wind settings. Note that ID conflicts are resolved automatically upon export, so changing it is not necessary",#TODO Add description
		default = 1,
		)
	windDirection: EnumProperty(
		name="Wind Direction",
		description="Apply Data to attribute.",
		items=getWindDirections,
		default = 1,
		)
	windCount: IntProperty(
		name = "Wind Count",
		description="The wind components in use: the setup takes up to 5",#TODO Add description
		default = 1,
		max = 5,
		min = 0,
		)
	windType: EnumProperty(
		name="Wind Type",
		description="Apply Data to attribute.",
		items=getWindTypes,
		default = 3,
		)
	randomDamping: FloatProperty(
		name = "Random Damping",
		description="Scales the wind by a random factor between 1 - this and 1, drawn again every Random Damping Cycle (0 keeps the wind steady)",
		default = 0.5,
		)
	randomDampingCycle: FloatProperty(
		name = "Random Damping Cycle",
		description="In 1/60 s units: how long each Random Damping factor holds (the next one comes after this x 0.5 to 1), and how often Random Cycle Scaling draws a new scale",
		default = 3.0,
		)
	randomCycleScaling: FloatProperty(
		name = "Random Cycle Scaling",
		description="s stretches every component's Cycle and Interval by one random scale, clamp(1 - s + 2 s R, 0.1, 2) for R between 0 and 1, drawn again every Random Damping Cycle; above 0 each component also starts at a random phase. 0 keeps the scale 1 and starts every component at the start of its Interval. Common values are 0 and 1",
		default = 1.0,
		)
	unknown14: IntProperty(
		name = "Unknown (+0x14)",
		description="chain2: the 4 bytes after Random Cycle Scaling, kept as the file had them. Not a float; its meaning is unknown",
		default = 0,
		options = {'HIDDEN'},
		)
	
	dir0: FloatVectorProperty(
		name = "Direction 0",
		description="Direction 0",#TODO Add description
		default = (0.0,0.0,0.0),
		subtype = "XYZ",
		)
	min0: FloatProperty(
		name = "Direction 0 Min",
		description="Direction 0 Min",#TODO Add description
		default = 0.2,
		)
	max0: FloatProperty(
		name = "Direction 0 Max",
		description="Direction 0 Max",#TODO Add description
		default = 1.0,
		)
	phaseShift0: FloatProperty(
		name = "Direction 0 Phase Shift",
		description="MH Wilds does not read this field",
		default = 0.0,
		)
	cycle0: FloatProperty(
		name = "Direction 0 Cycle",
		description="Direction 0 Cycle",#TODO Add description
		default = 240.0,
		)
	interval0: FloatProperty(
		name = "Direction 0 Interval",
		description="At the start of each cycle the wind of this component is 0 for this long (also once on load)",
		default = 30.0,
		)
	
	dir1: FloatVectorProperty(
		name = "Direction 1",
		description="Direction 1",#TODO Add description
		default = (0.0,0.0,0.0),
		subtype = "XYZ"
		)
	min1: FloatProperty(
		name = "Direction 1 Min",
		description="Direction 1 Min",#TODO Add description
		default = 0.0,
		)
	max1: FloatProperty(
		name = "Direction 1 Max",
		description="Direction 1 Max",#TODO Add description
		default = 1.0,
		)
	phaseShift1: FloatProperty(
		name = "Direction 1 Phase Shift",
		description="MH Wilds does not read this field",
		default = 0.0,
		)
	cycle1: FloatProperty(
		name = "Direction 1 Cycle",
		description="Direction 1 Cycle",#TODO Add description
		default = 60.0,
		)
	interval1: FloatProperty(
		name = "Direction 1 Interval",
		description="At the start of each cycle the wind of this component is 0 for this long (also once on load)",
		default = 0.0,
		)
	
	dir2: FloatVectorProperty(
		name = "Direction 2",
		description="Direction 2",#TODO Add description
		default = (0.0,0.0,0.0),
		subtype = "XYZ"
		)
	min2: FloatProperty(
		name = "Direction 2 Min",
		description="Direction 2 Min",#TODO Add description
		default = 0.0,
		)
	max2: FloatProperty(
		name = "Direction 2 Max",
		description="Direction 2 Max",#TODO Add description
		default = 1.0,
		)
	phaseShift2: FloatProperty(
		name = "Direction 2 Phase Shift",
		description="MH Wilds does not read this field",
		default = 0.0,
		)
	cycle2: FloatProperty(
		name = "Direction 2 Cycle",
		description="Direction 2 Cycle",#TODO Add description
		default = 60.0,
		)
	interval2: FloatProperty(
		name = "Direction 2 Interval",
		description="At the start of each cycle the wind of this component is 0 for this long (also once on load)",
		default = 0.0,
		)
	
	dir3: FloatVectorProperty(
		name = "Direction 3",
		description="Direction 3",#TODO Add description
		default = (0.0,0.0,0.0),
		subtype = "XYZ"
		)
	min3: FloatProperty(
		name = "Direction 3 Min",
		description="Direction 3 Min",#TODO Add description
		default = 0.0,
		)
	max3: FloatProperty(
		name = "Direction 3 Max",
		description="Direction 3 Max",#TODO Add description
		default = 1.0,
		)
	phaseShift3: FloatProperty(
		name = "Direction 3 Phase Shift",
		description="MH Wilds does not read this field",
		default = 0.0,
		)
	cycle3: FloatProperty(
		name = "Direction 3 Cycle",
		description="Direction 3 Cycle",#TODO Add description
		default = 60.0,
		)
	interval3: FloatProperty(
		name = "Direction 3 Interval",
		description="At the start of each cycle the wind of this component is 0 for this long (also once on load)",
		default = 0.0,
		)
	
	dir4: FloatVectorProperty(
		name = "Direction 4",
		description="Direction 4",#TODO Add description
		default = (0.0,0.0,0.0),
		subtype = "XYZ"
		)
	min4: FloatProperty(
		name = "Direction 4 Min",
		description="Direction 4 Min",#TODO Add description
		default = 0.0,
		)
	max4: FloatProperty(
		name = "Direction 4 Max",
		description="Direction 4 Max",#TODO Add description
		default = 1.0,
		)
	phaseShift4: FloatProperty(
		name = "Direction 4 Phase Shift",
		description="MH Wilds does not read this field",
		default = 0.0,
		)
	cycle4: FloatProperty(
		name = "Direction 4 Cycle",
		description="Direction 4 Cycle",#TODO Add description
		default = 60.0,
		)
	interval4: FloatProperty(
		name = "Direction 4 Interval",
		description="At the start of each cycle the wind of this component is 0 for this long (also once on load)",
		default = 0.0,
		)
	
  
def getWindSettings(WindSettingsData,targetObject,isChain2 = False):
	#Done manually to be able to account for chain version differences eventually
	targetObject.re_chain_windsettings.id = WindSettingsData.id
	#Stored raw: a value outside the enum is listed too
	targetObject.re_chain_windsettings["windDirection"] = WindSettingsData.windDirection
	targetObject.re_chain_windsettings.windCount = WindSettingsData.windCount
	if WindSettingsData.windType in (0,1,2,3):
		#Stored raw: chain2 lists only None and Wind Or Spring, but another type from the file is kept
		targetObject.re_chain_windsettings["windType"] = WindSettingsData.windType
	targetObject.re_chain_windsettings.randomDamping = WindSettingsData.randomDamping
	targetObject.re_chain_windsettings.randomDampingCycle = WindSettingsData.randomDampingCycle
	targetObject.re_chain_windsettings.randomCycleScaling = WindSettingsData.randomCycleScaling
	if hasattr(WindSettingsData,"unknown14"):#Chain2WindSettingsData only
		targetObject.re_chain_windsettings.unknown14 = toSigned32(WindSettingsData.unknown14)
	
	targetObject.re_chain_windsettings.dir0 = (WindSettingsData.dir0X,WindSettingsData.dir0Y,WindSettingsData.dir0Z)
	targetObject.re_chain_windsettings.min0 = WindSettingsData.min0
	targetObject.re_chain_windsettings.max0 = WindSettingsData.max0
	targetObject.re_chain_windsettings.phaseShift0 = WindSettingsData.phaseShift0
	targetObject.re_chain_windsettings.cycle0 = WindSettingsData.cycle0
	targetObject.re_chain_windsettings.interval0 = WindSettingsData.interval0
	
	targetObject.re_chain_windsettings.dir1 = (WindSettingsData.dir1X,WindSettingsData.dir1Y,WindSettingsData.dir1Z)
	targetObject.re_chain_windsettings.min1 = WindSettingsData.min1
	targetObject.re_chain_windsettings.max1 = WindSettingsData.max1
	targetObject.re_chain_windsettings.phaseShift1 = WindSettingsData.phaseShift1
	targetObject.re_chain_windsettings.cycle1 = WindSettingsData.cycle1
	targetObject.re_chain_windsettings.interval1 = WindSettingsData.interval1
	
	targetObject.re_chain_windsettings.dir2 = (WindSettingsData.dir2X,WindSettingsData.dir2Y,WindSettingsData.dir2Z)
	targetObject.re_chain_windsettings.min2 = WindSettingsData.min2
	targetObject.re_chain_windsettings.max2 = WindSettingsData.max2
	targetObject.re_chain_windsettings.phaseShift2 = WindSettingsData.phaseShift2
	targetObject.re_chain_windsettings.cycle2 = WindSettingsData.cycle2
	targetObject.re_chain_windsettings.interval2 = WindSettingsData.interval2
	
	targetObject.re_chain_windsettings.dir3 = (WindSettingsData.dir3X,WindSettingsData.dir3Y,WindSettingsData.dir3Z)
	targetObject.re_chain_windsettings.min3 = WindSettingsData.min3
	targetObject.re_chain_windsettings.max3 = WindSettingsData.max3
	targetObject.re_chain_windsettings.phaseShift3 = WindSettingsData.phaseShift3
	targetObject.re_chain_windsettings.cycle3 = WindSettingsData.cycle3
	targetObject.re_chain_windsettings.interval3 = WindSettingsData.interval3
	
	targetObject.re_chain_windsettings.dir4 = (WindSettingsData.dir4X,WindSettingsData.dir4Y,WindSettingsData.dir4Z)
	targetObject.re_chain_windsettings.min4 = WindSettingsData.min4
	targetObject.re_chain_windsettings.max4 = WindSettingsData.max4
	targetObject.re_chain_windsettings.phaseShift4 = WindSettingsData.phaseShift4
	targetObject.re_chain_windsettings.cycle4 = WindSettingsData.cycle4
	targetObject.re_chain_windsettings.interval4 = WindSettingsData.interval4
	
def setWindSettingsData(WindSettingsData,targetObject,isChain2 = False):
	WindSettingsData.id = targetObject.re_chain_windsettings.id 
	WindSettingsData.windDirection = int(targetObject.re_chain_windsettings.windDirection)
	WindSettingsData.windCount = targetObject.re_chain_windsettings.windCount 
	WindSettingsData.windType = int(targetObject.re_chain_windsettings.windType)
	WindSettingsData.randomDamping = targetObject.re_chain_windsettings.randomDamping 
	WindSettingsData.randomDampingCycle = targetObject.re_chain_windsettings.randomDampingCycle 
	WindSettingsData.randomCycleScaling = targetObject.re_chain_windsettings.randomCycleScaling 
	if hasattr(WindSettingsData,"unknown14"):#Chain2WindSettingsData only
		WindSettingsData.unknown14 = targetObject.re_chain_windsettings.unknown14 & 0xFFFFFFFF
	
	WindSettingsData.dir0X = targetObject.re_chain_windsettings.dir0[0]
	WindSettingsData.dir0Y = targetObject.re_chain_windsettings.dir0[1]
	WindSettingsData.dir0Z = targetObject.re_chain_windsettings.dir0[2]
	
	WindSettingsData.min0 = targetObject.re_chain_windsettings.min0 
	WindSettingsData.max0 = targetObject.re_chain_windsettings.max0 
	WindSettingsData.phaseShift0 = targetObject.re_chain_windsettings.phaseShift0 
	WindSettingsData.cycle0 = targetObject.re_chain_windsettings.cycle0 
	WindSettingsData.interval0 = targetObject.re_chain_windsettings.interval0 
	
	WindSettingsData.dir1X = targetObject.re_chain_windsettings.dir1[0]
	WindSettingsData.dir1Y = targetObject.re_chain_windsettings.dir1[1]
	WindSettingsData.dir1Z = targetObject.re_chain_windsettings.dir1[2]
	
	WindSettingsData.min1 = targetObject.re_chain_windsettings.min1 
	WindSettingsData.max1 = targetObject.re_chain_windsettings.max1 
	WindSettingsData.phaseShift1 = targetObject.re_chain_windsettings.phaseShift1 
	WindSettingsData.cycle1 = targetObject.re_chain_windsettings.cycle1 
	WindSettingsData.interval1 = targetObject.re_chain_windsettings.interval1 
	
	WindSettingsData.dir2X = targetObject.re_chain_windsettings.dir2[0]
	WindSettingsData.dir2Y = targetObject.re_chain_windsettings.dir2[1]
	WindSettingsData.dir2Z = targetObject.re_chain_windsettings.dir2[2]
	
	WindSettingsData.min2 = targetObject.re_chain_windsettings.min2 
	WindSettingsData.max2 = targetObject.re_chain_windsettings.max2 
	WindSettingsData.phaseShift2 = targetObject.re_chain_windsettings.phaseShift2 
	WindSettingsData.cycle2 = targetObject.re_chain_windsettings.cycle2 
	WindSettingsData.interval2 = targetObject.re_chain_windsettings.interval2 
	
	WindSettingsData.dir3X = targetObject.re_chain_windsettings.dir3[0]
	WindSettingsData.dir3Y = targetObject.re_chain_windsettings.dir3[1]
	WindSettingsData.dir3Z = targetObject.re_chain_windsettings.dir3[2]
	
	WindSettingsData.min3 = targetObject.re_chain_windsettings.min3 
	WindSettingsData.max3 = targetObject.re_chain_windsettings.max3 
	WindSettingsData.phaseShift3 = targetObject.re_chain_windsettings.phaseShift3 
	WindSettingsData.cycle3 = targetObject.re_chain_windsettings.cycle3 
	WindSettingsData.interval3 = targetObject.re_chain_windsettings.interval3 
	
	WindSettingsData.dir4X = targetObject.re_chain_windsettings.dir4[0]
	WindSettingsData.dir4Y = targetObject.re_chain_windsettings.dir4[1]
	WindSettingsData.dir4Z = targetObject.re_chain_windsettings.dir4[2]
	
	WindSettingsData.min4 = targetObject.re_chain_windsettings.min4 
	WindSettingsData.max4 = targetObject.re_chain_windsettings.max4 
	WindSettingsData.phaseShift4 = targetObject.re_chain_windsettings.phaseShift4 
	WindSettingsData.cycle4 = targetObject.re_chain_windsettings.cycle4 
	WindSettingsData.interval4 = targetObject.re_chain_windsettings.interval4 

class ChainSettingSubDataPropertyGroup(bpy.types.PropertyGroup):

    values: bpy.props.IntVectorProperty(
		name = "Values",
        size = 7,
		min = 0,
		max = 255,
    )
class CHAIN_UL_ChainSettingsSubDataList(bpy.types.UIList):
	
	def draw_item(self, context, layout, data, item, icon, active_data, active_propname, index):
        # Display the properties of each item in the UIList
		layout.prop(item,"values")
	# Disable double-click to rename
	def invoke(self, context, event):
		return {'PASS_THROUGH'}


SPRING_CALC_TYPES = [("0", "ChainSpringCalcType_Position", "Pulls the node straight back to its rest position", 0),
					 ("1", "ChainSpringCalcType_Rotation", "Turns the node back to its rest direction about its parent, keeping the distance. Much weaker than Position at the same Spring Force", 1),
					 ("2", "ChainSpringCalcType_VFRPosition", "", 2), ("3", "ChainSpringCalcType_VFRRotation", "", 3)]
#chain2 has the game's own enum, SpringCalcType
CHAIN2_SPRING_CALC_TYPES = [(key, name.replace("ChainSpringCalcType_", "SpringCalcType_"), description, value) for key, name, description, value in SPRING_CALC_TYPES[:2]]

def getSpringCalcTypes(self, context):
	#MH Wilds (chain2) has Position and Rotation only
	try:
		isChain2 = bpy.context.scene.re_chain_toolpanel.chainFileType == "chain2"
	except Exception:
		isChain2 = False
	if not isChain2:
		return SPRING_CALC_TYPES
	#Keep a VFR type a chain2 file came with (read raw, so this callback is not asked again)
	stored = self.get("springCalcType",0) if self is not None else 0
	return (SPRING_CALC_TYPES[:2] if useLegacyNames() else CHAIN2_SPRING_CALC_TYPES) + ([SPRING_CALC_TYPES[stored]] if stored in (2,3) else [])

ANGLE_MODES = [("0", "AngleMode_Free", "Any Direction", 0),
	("1", "AngleMode_LimitCone", "Limit Node Direction to Cone", 1),
	("2", "AngleMode_LimitHinge", "Swings in the frame's X-Y plane only (turns about Z)", 2),
	("3", "AngleMode_LimitConeBox", "The cone cut by the slab |z| <= Angle Limit Distance x length", 3),
	("4", "AngleMode_LimitOval", "Frame Z squeezed by Angle Limit Distance (0 locks Z)", 4),
	("5", "AngleMode_LimitElliptic", "Runs the round cone, the same as Limit Cone", 5)]

def getAngleModes(self, context):
	#chain2 (MH Wilds, Onimusha) files never use Elliptic, and the game clamps it as a round cone
	try:
		isChain2 = bpy.context.scene.re_chain_toolpanel.chainFileType == "chain2"
	except Exception:
		isChain2 = False
	if not isChain2:
		return ANGLE_MODES
	#Keep an Elliptic a chain2 file came with (read raw, so this callback is not asked again)
	stored = self.get("angleMode",1) if self is not None else 1
	return ANGLE_MODES[:5] + ([ANGLE_MODES[5]] if stored == 5 else [])

class chainSettingsPropertyGroup(bpy.types.PropertyGroup):

	fileWindID: IntProperty(
		name = "Wind ID (without a parent)",
		description = "The wind ID written when this object is not parented to a wind settings object (otherwise that wind's ID is), and always for a group imported from a file; the game reads it on groups without Wind from Setting. -1 is no wind",
		default = 0,
		min = -1,
		max = 127,
		)
	id: IntProperty(
		name = "ID",
		description="Set the ID of the chain settings. Note that ID conflicts are resolved automatically upon export, so changing it is not necessary",
		default = 0,
		)
	colliderFilterInfoPath: StringProperty(
		name = "Collider Filter Info",
		description = "Set the file path of collider filter file (.cfil)",
		default = "",
		)
	sprayParameterArc: FloatProperty(
		name = "Spray Parameter Arc",
		description = "Spray Parameter Arc",#TODO Add description
		default = 0.0,
		)
	sprayParameterFrequency: FloatProperty(
		name = "Spray Parameter Frequency",
		description = "Spray Parameter Frequency",#TODO Add description
		default = 0.0,
		)
	sprayParameterCurve1: FloatProperty(
		name = "Spray Parameter Curve 1",
		description = "Spray Parameter Curve 1",#TODO Add description
		default = 0.0,
		)
	sprayParameterCurve2: FloatProperty(
		name = "Spray Parameter Curve 2",
		description = "Spray Parameter Curve 2",#TODO Add description
		default = 0.0,
		)
	chainType: EnumProperty(
		name="Chain Type",
		description="Apply Data to attribute.",
		items=[ ("0", "ChainType_Chain", ""),
				("1", "ChainType_Shooter", ""),
			  ]
		)
	settingsAttrFlags: IntProperty(
		name="Setting Attribute Flags",
		description="Bit flags; use the button to tick them: Default (groups whose setting ID matches no setting fall back to this one), Virtual Ground Root / Target (together the Virtual Ground Type, not two switches), Ignore Same Setting Group Collision and Use Reduce Distance Curve",
		default = 0,
		)
	muzzleDirection: EnumProperty(
		name="Muzzle Direction",
		description="Apply Data to attribute.",
		items=[ ("0", "DirectionOfEmission_Global", ""),
				("1", "DirectionOfEmission_Local", ""),
				("2", "DirectionOfEmission_GroupLocal", ""),
			  ]
		)
	gravity: FloatVectorProperty(
		name = "Gravity",
		description="Gravity",#TODO Add description
		default = (0.0,-9.8,0.0),
		subtype = "XYZ"
		)
	muzzleVelocity: FloatVectorProperty(
		name = "Muzzle Velocity",
		description="Muzzle Velocity",#TODO Add description
		default = (0.0,0.0,3.0),
		subtype = "XYZ",
		unit = "VELOCITY"
		)
	damping: FloatProperty(
		name = "Damping",
		description = "The tip's damping: with Min Damping (the root's) it is blended down the chain by Damping Power, then clamped to 0-1 x the damping rate",#TODO Add description
		default = 0.1,
		soft_min = 0.00,
		soft_max = 1.00,
		)
	secondDamping: FloatProperty(
		name = "Second Damping",
		description = "The tip's damping above Second Damping Speed (blended from Second Min Damping like the first pair)",#TODO Add description
		default = 0.05,
		soft_min = 0.00,
		soft_max = 1.00,
		)
	secondDampingSpeed: FloatProperty(
		name = "Second Damping Speed",
		description = "The node speed (m/s) from which the second damping applies; 0 turns the second damping off",
		default = 0.00,
		)
	minDamping: FloatProperty(
		name = "Min Damping",
		description = "The root's damping, not a floor: blended to Damping at the tip by Damping Power (t = node index / (count - 1))\nVersion 24 and above",#TODO Add description
		default = 0.1,
		soft_min = 0.00,
		soft_max = 1.00,
		)
	secondMinDamping: FloatProperty(
		name = "Second Min Damping",
		description = "The root's second damping, blended to Second Damping by Second Damping Power\nVersion 24 and above",#TODO Add description
		default = 0.05,
		soft_min = 0.00,
		soft_max = 1.00,
		)
	dampingPow: FloatProperty(
		name = "Damping Power",
		description = "The exponent of the root-to-tip blend (t^power); 0 makes every node take Damping (Min Damping ignored), below 0 uses the exponent -1/power. No name in the game\nVersion 24 and above only",#TODO Add description
		default = 1.00,
		)
	secondDampingPow: FloatProperty(
		name = "Second Damping Power",
		description = "The exponent of the second damping's root-to-tip blend; 0 ignores Second Min Damping. No name in the game\nVersion 24 and above only",#TODO Add description
		default = 1.0,
		)
	collideMaxVelocity: FloatProperty(
		name = "Collide Max Velocity",
		description = "Collide Max Velocity\nVersion 24 and above only",#TODO Add description
		default = 0.00,
		unit = "VELOCITY"
		)
	
	springForce: FloatProperty(
		name = "Spring Force",
		description = "How hard nodes will spring back to their resting position",
		default = 0.00,
		)
	springLimitRate: FloatProperty(
		name = "Spring Limit Rate",
		description = "Above 0 the spring leaves a node alone inside a cone around its angle limit direction (half angle = half the parent node's angle limit x this) and outside pulls it back only to the cone. 1 or more: the spring never acts. Needs the group's Angle Limit flag and an angle limit on the parent node\nVersion 24 and above only",
		default = 0.00,
		)
	springMaxVelocity: FloatProperty(
		name = "Spring Max Velocity",
		description = "Spring Max Velocity\nVersion 24 and above only",#TODO Add description
		default = 0.00,
		unit = "VELOCITY"
		)
	springCalcType: EnumProperty(
		name="Spring Calc Type",
		description="How the spring pulls a node back.\nVersion 24 and above only",
		items=getSpringCalcTypes,
		)
	windDelayType: EnumProperty(
		name="Wind Delay Type",
		description="How the stage (environment) wind travels along the chain, for groups with Environment Wind ticked.\nVersion 24 and above",
		items=[ ("0", "WindDelayType_None", "No delay: every node feels the same gust at the same moment"),
				("1", "WindDelayType_Auto", "The gust travels at the current stage wind's speed"),
				("2", "WindDelayType_Manual", "The gust travels at Wind Delay Speed"),
			  ],
		default = "1",
		)
	reduceSelfDistanceRate: FloatProperty(
		name = "Reduce Distance",
		description = "The share of the owner's motion free nodes are carried along with",#TODO Add description
		default = 0.5,
		soft_min = 0.00,
		soft_max = 1.00,
		)
	secondReduceDistanceRate: FloatProperty(
		name = "Second Reduce Distance",
		description = "That share while the root moves faster than Second Reduce Distance Speed",#TODO Add description
		default = 0.5,
		soft_min = 0.00,
		soft_max = 1.00,
		)
	secondReduceDistanceSpeed: FloatProperty(
		name = "Second Reduce Distance Speed",
		description = "The chain root's speed (m/s) above which Second Reduce Distance is used; 0 never switches",
		default = 0.00,
		)
	friction: FloatProperty(
		name = "Friction",
		description = "Friction",#TODO Add description
		default = 0.00,
		soft_min = 0.00,
		soft_max = 1.00,
		)
	shockAbsorptionRate: FloatProperty(
		name = "Shock Absorption Rate",
		description = "Shock Absorption Rate",#TODO Add description
		default = 0.00,
		soft_min = 0.00,
		soft_max = 1.00,
		)
	coefOfElasticity: FloatProperty(
		name = "Elastic Coef",
		description = "How softly segment lengths are restored, not the spring: stiffness = 1 - clamp(coef x elastic rate)^(rate x dt); 0 restores lengths fully, 1 not at all",#TODO Add description
		default = 0.00,
		soft_min = 0.00,
		soft_max = 1.00,
		)
	coefOfExternalForces: FloatProperty(
		name = "Coefficient Of External Forces",
		description = "MH Wilds does not read this field. No name in the game",
		default = 0.00,
		soft_min = 0.00,
		soft_max = 1.00,
		)
	stretchInteractionRatio: FloatProperty(
		name = "Stretch Interaction Ratio",
		description = "Its effect is unknown. No name in the game",
		default = 0.5,
		soft_min = 0.00,
		soft_max = 1.00,
		)
	angleLimitInteractionRatio: FloatProperty(
		name = "Angle Limit Interaction Ratio",
		description = "MH Wilds does not read this field: the parent node always takes 0.3 of an angle limit correction. No name in the game",
		default = 0.5,
		soft_min = 0.00,
		soft_max = 1.00,
		)
	shootingElasticLimitRate: FloatProperty(
		name = "Shooting Elastic Limit Rate",
		description = "Shooting Elastic Limit Rate",#TODO Add description
		default = 0.00,
		
		)

	groupDefaultAttr: IntProperty(
		name="Group Default Attribute",
		description="Used only by groups with Collision from Setting ticked, and only for its collision switches (Self Collision, Chain Collisions, Virtual Ground, Environment Collision, Collision Group, Scene Colliders). In MH Wilds the link collisions read its Chain Collisions, Environment Collision and Scene Colliders from the setting the header's Default Setting Index picks. Other flags are ignored. No name in the game",
		default = 65536,
		)
	windEffectCoef: FloatProperty(
		name = "Wind Effect Coef",
		description = "Scales the chain's own Wind Settings. The stage (environment) wind uses Env Wind Effect Coef instead, on groups with Environment Wind ticked",#TODO Add description
		default = 0.5,
		soft_min = 0.00,
		soft_max = 1.00,
		)
	velocityLimit: FloatProperty(
		name = "Velocity Limit",
		description = "Velocity Limit",#TODO Add description
		default = 0.00,
		unit = "VELOCITY"
		)
	hardness: FloatProperty(
		name = "Hardness",
		description = "Hardness",#TODO Add description
		default = 0.00,
		soft_min = 0.00,
		soft_max = 1.00,
		)
	windDelaySpeed: FloatProperty(
		name = "Wind Delay Speed",
		description = "How fast the stage wind's gust travels along the chain; used only with Wind Delay Type Manual. 0 is no delay.\nCapcom Example Values RE4: [0.0]\nVersion 48 and above only",
		default = 0.00,
		)
	envWindEffectCoef: FloatProperty(
		name = "Env Wind Effect Coef",
		description = "Scales the stage (environment) wind, for groups with Environment Wind ticked",
		default = 0.25,
		)
	motionForce: FloatProperty(
		name = "Motion Force",
		description = "Capcom Example Values RE4: [0.0, 1.0, 5.0, 20.0, 30.0, 40.0, 41.0, 45.0, 50.0, 53.0, 60.0, 65.0]\nVersion 52 and above only",
		default = 0.00,
		)
	
	windDelayType: EnumProperty(
		name="Wind Delay Type",
		description="How the stage (environment) wind travels along the chain, for groups with Environment Wind ticked.\nVersion 24 and above",
		items=[ ("0", "WindDelayType_None", "No delay: every node feels the same gust at the same moment"),
				("1", "WindDelayType_Auto", "The gust travels at the current stage wind's speed"),
				("2", "WindDelayType_Manual", "The gust travels at Wind Delay Speed"),
			  ],
		default = "1",
		)
	motionForceCalcTypeTail: IntProperty(
		name = "Motion Force Calculation Type Tail",
		description = "The 3 bytes after Motion Force Calc Type, kept as the file had them",
		default = 0,
		options = {'HIDDEN'},
		)
	elasticLimit: FloatProperty(
		name = "Elastic Limit",
		description = "The stretch cap for segments whose Elastic Coef leaves them soft. Usually 0",
		default = 0.0,
		)
	motionForceCalcType: EnumProperty(
		name="Motion Force Calc Type",
		description="How the motion force is worked out. Init Shape Force is usually used on props, NPCs and environment objects\nVersion 9 and above",
		items=[ ("0", "MotionForceCalcType_MotionForce", ""),
				("1", "MotionForceCalcType_InitShapeForce", "On each pose reset, works out one fixed force per free node that cancels gravity and pushes along the node's direction at that moment, by Motion Force. The force then turns with the chain root; changes to Motion Force or the pose apply from the next reset"),
			  ]
		)
	#chain2 subdata
	unknQuaternion: FloatVectorProperty(
		name = "Unknown 0",
		description="Quaternion Maybe (Always (0.0,0.0,0.0,1.0))",
		default = (0.0,0.0,0.0,1.0),
		subtype = "XYZ",
		size = 4,
		)
	unknPos: FloatVectorProperty(
		name = "Unknown 1",
		description="Position Maybe (Always (0.0,0.0,0.0))",
		default = (0.0,0.0,0.0),
		subtype = "XYZ",
		)
	subDataList_items: CollectionProperty(type=ChainSettingSubDataPropertyGroup)
	subDataList_index: IntProperty(name="")
def getChainSettings(ChainSettingsData,targetObject,isChain2 = False):
	#Done manually to be able to account for chain version differences eventually
	targetObject.re_chain_chainsettings.id = ChainSettingsData.id
	targetObject.re_chain_chainsettings.fileWindID = getattr(ChainSettingsData,"windID",0)
	targetObject.re_chain_chainsettings.colliderFilterInfoPath = str(ChainSettingsData.colliderFilterInfoPath)
	if not isChain2:
		targetObject.re_chain_chainsettings.sprayParameterArc = ChainSettingsData.sprayParameterArc
		targetObject.re_chain_chainsettings.sprayParameterFrequency = ChainSettingsData.sprayParameterFrequency
		targetObject.re_chain_chainsettings.sprayParameterCurve1 = ChainSettingsData.sprayParameterCurve1
		targetObject.re_chain_chainsettings.sprayParameterCurve2 = ChainSettingsData.sprayParameterCurve2
		targetObject.re_chain_chainsettings.chainType = str(ChainSettingsData.chainType)
		targetObject.re_chain_chainsettings.muzzleDirection = str(ChainSettingsData.muzzleDirection)
		targetObject.re_chain_chainsettings.shootingElasticLimitRate = ChainSettingsData.shootingElasticLimitRate
		targetObject.re_chain_chainsettings.muzzleVelocity = (ChainSettingsData.muzzleVelocityX,ChainSettingsData.muzzleVelocityY,ChainSettingsData.muzzleVelocityZ)
	else:
		targetObject.re_chain_chainsettings.motionForceCalcType = str(ChainSettingsData.motionForceCalcType)
		targetObject.re_chain_chainsettings.elasticLimit = getattr(ChainSettingsData,"elasticLimit",0.0)
		targetObject.re_chain_chainsettings.motionForceCalcTypeTail = getattr(ChainSettingsData,"padding",0) & 0xFFFFFF
		targetObject.re_chain_chainsettings.unknQuaternion = (ChainSettingsData.subDataUnkn0,ChainSettingsData.subDataUnkn1,ChainSettingsData.subDataUnkn2,ChainSettingsData.subDataUnkn3)
		targetObject.re_chain_chainsettings.unknPos = (ChainSettingsData.subDataUnkn4,ChainSettingsData.subDataUnkn5,ChainSettingsData.subDataUnkn6)
		for subData in ChainSettingsData.subDataList:
			newListItem = targetObject.re_chain_chainsettings.subDataList_items.add()
			newListItem.values = (subData.unkn0,subData.unkn1A,subData.unkn1B,subData.unkn1C,subData.unkn1D,subData.unkn2,subData.unkn3)
	targetObject.re_chain_chainsettings.settingsAttrFlags = ChainSettingsData.settingsAttrFlags
	
	targetObject.re_chain_chainsettings.gravity = (ChainSettingsData.gravityX,ChainSettingsData.gravityY,ChainSettingsData.gravityZ)
	
	targetObject.re_chain_chainsettings.damping = ChainSettingsData.damping
	targetObject.re_chain_chainsettings.secondDamping = ChainSettingsData.secondDamping
	targetObject.re_chain_chainsettings.secondDampingSpeed = ChainSettingsData.secondDampingSpeed
	targetObject.re_chain_chainsettings.minDamping = ChainSettingsData.minDamping
	targetObject.re_chain_chainsettings.secondMinDamping = ChainSettingsData.secondMinDamping
	targetObject.re_chain_chainsettings.dampingPow = ChainSettingsData.dampingPow
	targetObject.re_chain_chainsettings.secondDampingPow = ChainSettingsData.secondDampingPow
	targetObject.re_chain_chainsettings.collideMaxVelocity = ChainSettingsData.collideMaxVelocity
	targetObject.re_chain_chainsettings.springForce = ChainSettingsData.springForce
	targetObject.re_chain_chainsettings.springLimitRate = ChainSettingsData.springLimitRate
	targetObject.re_chain_chainsettings.springMaxVelocity = ChainSettingsData.springMaxVelocity
	if ChainSettingsData.springCalcType in (0,1,2,3):
		#Stored raw: chain2 lists only Position and Rotation, but a VFR type from the file is kept
		targetObject.re_chain_chainsettings["springCalcType"] = ChainSettingsData.springCalcType
	targetObject.re_chain_chainsettings.windDelayType = str(ChainSettingsData.windDelayType)
	targetObject.re_chain_chainsettings.reduceSelfDistanceRate = ChainSettingsData.reduceSelfDistanceRate
	targetObject.re_chain_chainsettings.secondReduceDistanceRate = ChainSettingsData.secondReduceDistanceRate
	targetObject.re_chain_chainsettings.secondReduceDistanceSpeed = ChainSettingsData.secondReduceDistanceSpeed
	targetObject.re_chain_chainsettings.friction = ChainSettingsData.friction
	targetObject.re_chain_chainsettings.shockAbsorptionRate = ChainSettingsData.shockAbsorptionRate
	targetObject.re_chain_chainsettings.coefOfElasticity = ChainSettingsData.coefOfElasticity
	targetObject.re_chain_chainsettings.coefOfExternalForces = ChainSettingsData.coefOfExternalForces
	targetObject.re_chain_chainsettings.stretchInteractionRatio = ChainSettingsData.stretchInteractionRatio
	targetObject.re_chain_chainsettings.angleLimitInteractionRatio = ChainSettingsData.angleLimitInteractionRatio
		
	targetObject.re_chain_chainsettings.groupDefaultAttr = ChainSettingsData.groupDefaultAttr

	targetObject.re_chain_chainsettings.windEffectCoef = ChainSettingsData.windEffectCoef
	targetObject.re_chain_chainsettings.velocityLimit = ChainSettingsData.velocityLimit
	targetObject.re_chain_chainsettings.hardness = ChainSettingsData.hardness
	targetObject.re_chain_chainsettings.windDelaySpeed = ChainSettingsData.windDelaySpeed
	targetObject.re_chain_chainsettings.envWindEffectCoef = ChainSettingsData.envWindEffectCoef
	targetObject.re_chain_chainsettings.motionForce = ChainSettingsData.motionForce

def setChainSettingsData(ChainSettingsData,targetObject,isChain2 = False):
	ChainSettingsData.id = targetObject.re_chain_chainsettings.id 
	ChainSettingsData.colliderFilterInfoPath = str(targetObject.re_chain_chainsettings.colliderFilterInfoPath) 
	if not isChain2:
		ChainSettingsData.sprayParameterArc = targetObject.re_chain_chainsettings.sprayParameterArc 
		ChainSettingsData.sprayParameterFrequency = targetObject.re_chain_chainsettings.sprayParameterFrequency 
		ChainSettingsData.sprayParameterCurve1 = targetObject.re_chain_chainsettings.sprayParameterCurve1 
		ChainSettingsData.sprayParameterCurve2 = targetObject.re_chain_chainsettings.sprayParameterCurve2 
		ChainSettingsData.chainType = int(targetObject.re_chain_chainsettings.chainType)
		ChainSettingsData.muzzleDirection = int(targetObject.re_chain_chainsettings.muzzleDirection)
		ChainSettingsData.muzzleVelocityX = targetObject.re_chain_chainsettings.muzzleVelocity[0]
		ChainSettingsData.muzzleVelocityY = targetObject.re_chain_chainsettings.muzzleVelocity[1]
		ChainSettingsData.muzzleVelocityZ = targetObject.re_chain_chainsettings.muzzleVelocity[2]
		ChainSettingsData.shootingElasticLimitRate = targetObject.re_chain_chainsettings.shootingElasticLimitRate 
	else:
		ChainSettingsData.motionForceCalcType = int(targetObject.re_chain_chainsettings.motionForceCalcType)
		ChainSettingsData.elasticLimit = targetObject.re_chain_chainsettings.elasticLimit
		ChainSettingsData.padding = targetObject.re_chain_chainsettings.motionForceCalcTypeTail
		ChainSettingsData.subDataUnkn0 = targetObject.re_chain_chainsettings.unknQuaternion[0]
		ChainSettingsData.subDataUnkn1 = targetObject.re_chain_chainsettings.unknQuaternion[1]
		ChainSettingsData.subDataUnkn2 = targetObject.re_chain_chainsettings.unknQuaternion[2]
		ChainSettingsData.subDataUnkn3 = targetObject.re_chain_chainsettings.unknQuaternion[3]
		ChainSettingsData.subDataUnkn4 = targetObject.re_chain_chainsettings.unknPos[0]
		ChainSettingsData.subDataUnkn5 = targetObject.re_chain_chainsettings.unknPos[1]
		ChainSettingsData.subDataUnkn6 = targetObject.re_chain_chainsettings.unknPos[2]
		ChainSettingsData.subDataList = []
		for item in targetObject.re_chain_chainsettings.subDataList_items:
			entry = Chain2SettingsSubData()
			#print(list(item.values))
			entry.unkn0 = item.values[0]
			entry.unkn1A = item.values[1]
			entry.unkn1B = item.values[2]
			entry.unkn1C = item.values[3]
			entry.unkn1D = item.values[4]
			entry.unkn2 = item.values[5]
			entry.unkn3 = item.values[6]
			ChainSettingsData.subDataList.append(entry)
		ChainSettingsData.subDataCount = len(ChainSettingsData.subDataList)
	ChainSettingsData.settingsAttrFlags = targetObject.re_chain_chainsettings.settingsAttrFlags
	
	
	ChainSettingsData.gravityX = targetObject.re_chain_chainsettings.gravity[0]
	ChainSettingsData.gravityY = targetObject.re_chain_chainsettings.gravity[1]
	ChainSettingsData.gravityZ = targetObject.re_chain_chainsettings.gravity[2]
	
	
	ChainSettingsData.damping = targetObject.re_chain_chainsettings.damping 
	ChainSettingsData.secondDamping = targetObject.re_chain_chainsettings.secondDamping 
	ChainSettingsData.secondDampingSpeed = targetObject.re_chain_chainsettings.secondDampingSpeed 
	ChainSettingsData.minDamping = targetObject.re_chain_chainsettings.minDamping 
	ChainSettingsData.secondMinDamping = targetObject.re_chain_chainsettings.secondMinDamping 
	ChainSettingsData.dampingPow = targetObject.re_chain_chainsettings.dampingPow 
	ChainSettingsData.secondDampingPow = targetObject.re_chain_chainsettings.secondDampingPow 
	ChainSettingsData.collideMaxVelocity = targetObject.re_chain_chainsettings.collideMaxVelocity 
	ChainSettingsData.springForce = targetObject.re_chain_chainsettings.springForce 
	ChainSettingsData.springLimitRate = targetObject.re_chain_chainsettings.springLimitRate 
	ChainSettingsData.springMaxVelocity = targetObject.re_chain_chainsettings.springMaxVelocity 
	ChainSettingsData.springCalcType = int(targetObject.re_chain_chainsettings.springCalcType)
	ChainSettingsData.windDelayType = int(targetObject.re_chain_chainsettings.windDelayType)
	ChainSettingsData.reduceSelfDistanceRate = targetObject.re_chain_chainsettings.reduceSelfDistanceRate 
	ChainSettingsData.secondReduceDistanceRate = targetObject.re_chain_chainsettings.secondReduceDistanceRate 
	ChainSettingsData.secondReduceDistanceSpeed = targetObject.re_chain_chainsettings.secondReduceDistanceSpeed 
	ChainSettingsData.friction = targetObject.re_chain_chainsettings.friction 
	ChainSettingsData.shockAbsorptionRate = targetObject.re_chain_chainsettings.shockAbsorptionRate 
	ChainSettingsData.coefOfElasticity = targetObject.re_chain_chainsettings.coefOfElasticity 
	ChainSettingsData.coefOfExternalForces = targetObject.re_chain_chainsettings.coefOfExternalForces 
	ChainSettingsData.stretchInteractionRatio = targetObject.re_chain_chainsettings.stretchInteractionRatio 
	ChainSettingsData.angleLimitInteractionRatio = targetObject.re_chain_chainsettings.angleLimitInteractionRatio 
	ChainSettingsData.groupDefaultAttr = targetObject.re_chain_chainsettings.groupDefaultAttr
	ChainSettingsData.windEffectCoef = targetObject.re_chain_chainsettings.windEffectCoef 
	ChainSettingsData.velocityLimit = targetObject.re_chain_chainsettings.velocityLimit 
	ChainSettingsData.hardness = targetObject.re_chain_chainsettings.hardness
	ChainSettingsData.windDelaySpeed = targetObject.re_chain_chainsettings.windDelaySpeed 
	ChainSettingsData.envWindEffectCoef = targetObject.re_chain_chainsettings.envWindEffectCoef 
	ChainSettingsData.motionForce = targetObject.re_chain_chainsettings.motionForce 
	if targetObject.parent.get("TYPE",None) == "RE_CHAIN_WINDSETTINGS":
		ChainSettingsData.windID = targetObject.parent.re_chain_windsettings.id
	else:
		ChainSettingsData.windID = targetObject.re_chain_chainsettings.fileWindID
	
class chainSubGroupPropertyGroup(bpy.types.PropertyGroup):

	subGroupID: IntProperty(
		name = "Sub Group ID",
		description="The sub-group replaces the group's setting and node records when the chain's preset id equals this",
		default = 1,
		)
	parentGroup: PointerProperty(
		name="Parent Chain Group",
		description = "Set the chain group that this subgroup belongs to",
		type=bpy.types.Object,
		poll = filterChainGroup
		)

class chainGroupPropertyGroup(bpy.types.PropertyGroup):

	fileWindID: IntProperty(
		name = "Wind ID (without a parent)",
		description = "The wind ID written when this object is not parented to a wind settings object (otherwise that wind's ID is), and always for a group imported from a file; the game reads it on groups without Wind from Setting. -1 is no wind",
		default = 0,
		min = -1,
		max = 127,
		)
	rotationOrder: IntProperty(
		name="Exe Order",
		description="The batch the group steps in; it never steps if this is above the header's Last Exe Order. Usually 0 to 6. In chain (not chain2) files this is the rotation order",
		default = 0,
		min = 0,
		max = 255,
		)
	autoBlendCheckNodeNo: IntProperty(
		name = "Auto Blend Check Node Number",
		description="Its effect is unknown. No name in the game",
		default = 0,
		)
	attrFlags: IntProperty(
		name="Attribute Flags",
		description="Bit flags; use the button to tick them. Each one is described in the dialog",
		default = 99339,
		)
	collisionFilterFlags: IntProperty(
		name="Collision Filter Flags",
		description="Controls how collisions will interact with surroundings",
		default = -1,
		)
	extraNodeLocalPos: FloatVectorProperty(
		name = "Extra Node Local Pos",
		description="For chain only",#TODO Add description
		default = (0.0,0.0,0.0),
		)
	tag0: IntProperty(
		name = "Tag 0",
		description="Tag 0\nVersion 35 and above only",#TODO Add description
		default = 0,
		)
	tag1: IntProperty(
		name = "Tag 1",
		description="Tag 1\nVersion 35 and above only",#TODO Add description
		default = 0,
		)
	tag2: IntProperty(
		name = "Tag 2",
		description="Tag 2\nVersion 35 and above only",#TODO Add description
		default = 0,
		)
	tag3: IntProperty(
		name = "Tag 3",
		description="Tag 3\nVersion 35 and above only",#TODO Add description
		default = 0,
		)
	hierarchyHash0: IntProperty(
		name = "Hierarchy Hash 0",
		description="Tag 0\nVersion 35 and above only",#TODO Add description
		default = 0,
		)
	hierarchyHash1: IntProperty(
		name = "Hierarchy Hash 1",
		description="Tag 1\nVersion 35 and above only",#TODO Add description
		default = 0,
		)
	hierarchyHash2: IntProperty(
		name = "Hierarchy Hash 2",
		description="Tag 2\nVersion 35 and above only",#TODO Add description
		default = 0,
		)
	hierarchyHash3: IntProperty(
		name = "Hierarchy Hash 3",
		description="Tag 3\nVersion 35 and above only",#TODO Add description
		default = 0,
		)
	dampingNoise0: FloatProperty(
		name = "Damping Noise 0",
		description = "Each group draws one random value uniform in [Damping Noise 0, Damping Noise 1] and adds it to its damping, only when the prefab's EnabledNoise is set. No name in the game\nVersion 35 and above only",#TODO Add description
		default = 0.00,
		)
	dampingNoise1: FloatProperty(
		name = "Damping Noise 1",
		description = "The upper end of the damping noise range (see Damping Noise 0). No name in the game\nVersion 35 and above only",#TODO Add description
		default = 0.00,
		)
	endRotConstMax: FloatProperty(
		name = "End Rotation Constant Max",
		description = "The wrap-around of End Rot Constraint's twist, not a cap: past this value the twist steps back by it. 4 pi (the usual value) wraps without changing the pose. No name in the game, and not the prefab's End Rot Constraint Blend Rate\nVersion 35 and above only",
		default = 12.566370964050293,
		)
	tagCount: IntProperty(
		name = "Tag Count",
		description="Not read: the tag filter compares Tag 0-3 directly\nVersion 35 and above only",#TODO Add description
		default = 0,
		)
	angleLimitDirectionMode: EnumProperty(
		name="Angle Limit Direction Mode",
		description="Base Pose is the usual mode; the effect of Motion Pose is unknown\nVersion 35 and above only",
		items=[ ("0", "AngleLimitDirectionMode_BasePose", ""),
				("1", "AngleLimitDirectionMode_MotionPose", ""),
			  ]
		)
	colliderQualityLevel: IntProperty(
		name = "Collider Quality Level",
		description="Its effect is unknown. No name in the game\nVersion 48 and above only",#TODO Add description
		default = 0,
		)
	
	clspFlags0: IntProperty(
		name = "CLSP Flags A",
		description="Bit mask (with the other CLSP Flags field, one 64-bit mask) of the CLSP tag groups to collide with: a CLSP shape is used when its mask meets this one. -1 collides with every shape, 0 with none. It only matters with the group's Scene Colliders switch on (its own, or the setting's with Collision from Setting).\nChain version 55 and above, and chain2 only",
		default = -1,
		)
	clspFlags1: IntProperty(
		name = "CLSP Flags B",
		description="Bit mask (with the other CLSP Flags field, one 64-bit mask) of the CLSP tag groups to collide with: a CLSP shape is used when its mask meets this one. -1 collides with every shape, 0 with none. It only matters with the group's Scene Colliders switch on (its own, or the setting's with Collision from Setting).\nChain version 55 and above, and chain2 only",
		default = -1,
		)
	
	#Chain2
	interpCount: IntProperty(
		name = "Node Interpolation Count",
		description="chain2: every (count + 1)-th file node is simulated, the ones between are filled in at output by Node Interpolation Mode",
		default = 0,
		)
	nodeInterpolationMode: EnumProperty(
		name="Node Interpolation Mode (chain2)",
		description="chain2: how the nodes Node Interpolation Count skips are filled in at output. No name in the game",
		items=[ ("0", "NodeInterpolationMode_None", "Each skipped node follows the one before it rigidly, keeping its rest offset"),
				("1", "NodeInterpolationMode_Linear", "Skipped nodes lie on the straight line between the simulated ones, spaced by rest length; position only. With only 2 simulated nodes every mode but None works this way"),
				("2", "NodeInterpolationMode_SplineLerp", "Skipped nodes lie on a spline through all the simulated nodes"),
				("3", "NodeInterpolationMode_FastSpline", "Skipped nodes lie on a curve through each three neighbouring simulated nodes; a very short span falls back to the midpoint"),
			  ],
		default = "3",
		)
def getChainGroup(ChainGroupData,targetObject,isChain2 = False):
	#Done manually to be able to account for chain version differences eventually
	targetObject.re_chain_chaingroup.rotationOrder = ChainGroupData.rotationOrder
	targetObject.re_chain_chaingroup.fileWindID = getattr(ChainGroupData,"windID",0)
	targetObject.re_chain_chaingroup.autoBlendCheckNodeNo = ChainGroupData.autoBlendCheckNodeNo
	targetObject.re_chain_chaingroup.attrFlags = ChainGroupData.attrFlags
	if not isChain2:
		targetObject.re_chain_chaingroup.collisionFilterFlags = ChainGroupData.collisionFilterFlags
		targetObject.re_chain_chaingroup.extraNodeLocalPos = (ChainGroupData.extraNodeLocalPosX,ChainGroupData.extraNodeLocalPosY,ChainGroupData.extraNodeLocalPosZ)
	targetObject.re_chain_chaingroup.tag0 = ChainGroupData.tag0
	targetObject.re_chain_chaingroup.tag1 = ChainGroupData.tag1
	targetObject.re_chain_chaingroup.tag2 = ChainGroupData.tag2
	targetObject.re_chain_chaingroup.tag3 = ChainGroupData.tag3
	targetObject.re_chain_chaingroup.hierarchyHash0 = ChainGroupData.hierarchyHash0
	targetObject.re_chain_chaingroup.hierarchyHash1 = ChainGroupData.hierarchyHash1
	targetObject.re_chain_chaingroup.hierarchyHash2 = ChainGroupData.hierarchyHash2
	targetObject.re_chain_chaingroup.hierarchyHash3 = ChainGroupData.hierarchyHash3
	targetObject.re_chain_chaingroup.dampingNoise0 = ChainGroupData.dampingNoise0
	targetObject.re_chain_chaingroup.dampingNoise1 = ChainGroupData.dampingNoise1
	targetObject.re_chain_chaingroup.endRotConstMax = ChainGroupData.endRotConstMax
	targetObject.re_chain_chaingroup.tagCount = ChainGroupData.tagCount
	targetObject.re_chain_chaingroup.angleLimitDirectionMode = str(ChainGroupData.angleLimitDirectionMode)
	targetObject.re_chain_chaingroup.colliderQualityLevel = ChainGroupData.colliderQualityLevel
	targetObject.re_chain_chaingroup.clspFlags0 = ChainGroupData.clspFlags0
	targetObject.re_chain_chaingroup.clspFlags1 = ChainGroupData.clspFlags1
	if isChain2:
		targetObject.re_chain_chaingroup.interpCount = ChainGroupData.interpCount
		targetObject.re_chain_chaingroup.nodeInterpolationMode = str(ChainGroupData.nodeInterpolationMode)
	
	
def setChainGroupData(ChainGroupData,targetObject,isChain2 = False):
	ChainGroupData.rotationOrder = targetObject.re_chain_chaingroup.rotationOrder
	ChainGroupData.autoBlendCheckNodeNo = targetObject.re_chain_chaingroup.autoBlendCheckNodeNo 
	ChainGroupData.attrFlags = targetObject.re_chain_chaingroup.attrFlags
	if not isChain2:
		ChainGroupData.collisionFilterFlags = targetObject.re_chain_chaingroup.collisionFilterFlags
		
		ChainGroupData.extraNodeLocalPosX = targetObject.re_chain_chaingroup.extraNodeLocalPos[0] 
		ChainGroupData.extraNodeLocalPosY = targetObject.re_chain_chaingroup.extraNodeLocalPos[1]
		ChainGroupData.extraNodeLocalPosZ = targetObject.re_chain_chaingroup.extraNodeLocalPos[2] 
	
	ChainGroupData.tag0 = targetObject.re_chain_chaingroup.tag0
	ChainGroupData.tag1 = targetObject.re_chain_chaingroup.tag1
	ChainGroupData.tag2 = targetObject.re_chain_chaingroup.tag2
	ChainGroupData.tag3 = targetObject.re_chain_chaingroup.tag3
	ChainGroupData.hierarchyHash0 = targetObject.re_chain_chaingroup.hierarchyHash0 
	ChainGroupData.hierarchyHash1 = targetObject.re_chain_chaingroup.hierarchyHash1 
	ChainGroupData.hierarchyHash2 = targetObject.re_chain_chaingroup.hierarchyHash2 
	ChainGroupData.hierarchyHash3 = targetObject.re_chain_chaingroup.hierarchyHash3 
	ChainGroupData.dampingNoise0 = targetObject.re_chain_chaingroup.dampingNoise0 
	ChainGroupData.dampingNoise1 = targetObject.re_chain_chaingroup.dampingNoise1 
	ChainGroupData.endRotConstMax = targetObject.re_chain_chaingroup.endRotConstMax 
	ChainGroupData.tagCount = targetObject.re_chain_chaingroup.tagCount 
	ChainGroupData.angleLimitDirectionMode = int(targetObject.re_chain_chaingroup.angleLimitDirectionMode)
	
	ChainGroupData.clspFlags0 = targetObject.re_chain_chaingroup.clspFlags0 
	ChainGroupData.clspFlags1 = targetObject.re_chain_chaingroup.clspFlags1
	
	if isChain2:
		ChainGroupData.interpCount = targetObject.re_chain_chaingroup.interpCount 
		ChainGroupData.nodeInterpolationMode = int(targetObject.re_chain_chaingroup.nodeInterpolationMode)
		
	if targetObject.get("windIDFromFile",False):#imported: the group record's own wind ID (read by the game on groups without Wind from Setting)
		ChainGroupData.windID = targetObject.re_chain_chaingroup.fileWindID
	elif targetObject.parent.get("TYPE",None) == "RE_CHAIN_WINDSETTINGS":
		ChainGroupData.windID = targetObject.parent.re_chain_windsettings.id
		
	elif targetObject.parent.parent.get("TYPE",None) == "RE_CHAIN_WINDSETTINGS":
		ChainGroupData.windID = targetObject.parent.parent.re_chain_windsettings.id
		
	else:
		ChainGroupData.windID = targetObject.re_chain_chaingroup.fileWindID


class chainNodePropertyGroup(bpy.types.PropertyGroup):
	angleLimitRad: FloatProperty(
		name = "Angle Limit (full cone angle)",
		description = "The cone's FULL opening angle: the node may swing half of it off the limit direction (20 degrees = +-10). 0, or more than 360 degrees, turns the limit off",
		default = 0.0,
		soft_min=0.0,
		soft_max=6.283185307179586,
        subtype = "ANGLE",
		update = update_AngleLimitRad
		)
	angleLimitDistance: FloatProperty(
		name = "Angle Limit Distance",
		description = "Used by Cone Box and Oval only. Cone Box: the swing's Z is capped at this x the segment length. Oval: the cone is flattened to this x its width (0 locks Z, 1 is round)",
		default = 0.00,
		soft_min=0.000,
		soft_max=1.000,
		update = update_AngleLimitMode
		)
	angleLimitRestitution: FloatProperty(
		name = "Angle Limit Restitution",
		description = "The bounce off the limit; read only for Hinge, with Angle Limit Bounce ticked on the group",#TODO Add description
		default = 0.00,
		)
	angleLimitRestituteStopSpeed: FloatProperty(
		name = "Angle Limit Restitute Stop Speed",
		description = "Below this speed the bounce stops; read only for Hinge, with Angle Limit Bounce ticked on the group",#TODO Add description
		default = 0.1,
		)
	collisionRadius: FloatProperty(
		name = "Collision Radius",
		description = "Times the group's length scale; 0 means no collision for the node",
		default = 0.03,
		update=update_NodeRadius,
		step = .1,
		soft_min = 0.00
		)
	collisionFilterFlags: IntProperty(
		name="Collision Filter Flags",
		description="Collision channels: two things collide only when their flags share a bit. Compared with the other node in Self Collision and Collision Group, and with the chain file's own collision shapes in Chain Collisions. CLSP shapes, the stage and link collisions do not use it",
		default = -1,
		)
	capsuleStretchRate0: FloatProperty(
		name = "Capsule Stretch Rate 0",
		description = "How far the capsule reaches from the next node toward this one (1: all the way). The capsule collides only if the two rates add up to more than 1",
		default = 1.0,
		soft_min=0.000,
		soft_max=1.000,
		update = update_NodeCapsule
		)
	capsuleStretchRate1: FloatProperty(
		name = "Capsule Stretch Rate 1",
		description = "How far the capsule reaches from this node toward the next one (1: all the way). The capsule collides only if the two rates add up to more than 1",
		default = 1.0,
		soft_min=0.000,
		soft_max=1.000,
		update = update_NodeCapsule
		)
	attrFlags: IntProperty(
		name="Attribute Flags",
		description="Bit flags; use the button to tick them. Extra Root Node, on the group's first node: the game adds a pinned extra root node and frees this node; such nodes take no share of the angle and length corrections. The effect of Part Motion Blend is unknown",
		default = 0,
		)
	windCoef: FloatProperty(
		name = "Wind Coefficient",
		description = "Scales the wind from the Wind Settings, not the stage wind",
		default = 1.0,
		soft_min=0.000,
		soft_max=20.000
		)
	angleMode: EnumProperty(
		name="Angle Mode",
		description="Apply Data to attribute.",
		items=getAngleModes,
		update = update_AngleLimitMode,
		default = 1,
		)
		
	collisionShape: EnumProperty(
		name="Collision Shape",
		description="Apply Data to attribute.",
		items=[ ("0", "ChainNodeCollisionShape_None", "No collision"),
				("1", "ChainNodeCollisionShape_Sphere", "A sphere on the node (free nodes only)"),
				("2", "ChainNodeCollisionShape_Capsule", "A capsule to the next node, ends set by the Capsule Stretch Rates; ignored on the last node"),
				("3", "ChainNodeCollisionShape_StretchCapsule", "MH Wilds skips this shape in every collision, the same as None. Capsule already shrinks its ends by the Capsule Stretch Rates"),
			   ],
		default = "1",
		update = update_NodeCapsule
		)
	attachType: IntProperty(
		name = "Attach Type",
		description="Attach Type",#TODO Add description
		default = 0,
		)
	rotationType: IntProperty(
		name = "Rotation Type",
		description="Rotation Type",#TODO Add description
		default = 0,
		)
	gravityCoef: FloatProperty(
		name = "Gravity Coefficient",
		description="Version 35 and above only",#TODO Add description
		default = 1.0,
		)
	
	constraintJntName: StringProperty(
		name="Constraint Joint Name",
		description="When this joint resolves, the game pins the node to it",
		default = "",
		)
	
	#chain2
	jointHash: StringProperty(
		name = "Joint Name Hash (chain2)",
		description="Read only when the header's Free Link Joint is set; otherwise the joints come from walking up from the terminate node",
		default = "2180083513",
		)
	basePos: FloatVectorProperty(
		name = "Base Position (chain2)",
		description="Overwritten by the game for every node that gets a joint\nFor chain2 files only",#TODO Add description
		default = (0.0,0.0,0.0),
		subtype = "XYZ",
		)
	
def getChainNode(ChainNodeData,targetObject,isChain2 = False):
	#Done manually to be able to account for chain version differences eventually
	targetObject.re_chain_chainnode.angleLimitRad = ChainNodeData.angleLimitRad
	targetObject.re_chain_chainnode.angleLimitDistance = ChainNodeData.angleLimitDistance
	targetObject.re_chain_chainnode.angleLimitRestitution = ChainNodeData.angleLimitRestitution
	targetObject.re_chain_chainnode.angleLimitRestituteStopSpeed = ChainNodeData.angleLimitRestituteStopSpeed
	targetObject.re_chain_chainnode.collisionRadius = ChainNodeData.collisionRadius
	targetObject.re_chain_chainnode.collisionFilterFlags = ChainNodeData.collisionFilterFlags
	targetObject.re_chain_chainnode.capsuleStretchRate0 = ChainNodeData.capsuleStretchRate0
	targetObject.re_chain_chainnode.capsuleStretchRate1 = ChainNodeData.capsuleStretchRate1
	targetObject.re_chain_chainnode.attrFlags = ChainNodeData.attrFlags
	targetObject.re_chain_chainnode.windCoef = ChainNodeData.windCoef
	if ChainNodeData.angleMode in (0,1,2,3,4,5):
		#Stored raw: chain2 lists no Elliptic, but one from the file is kept
		targetObject.re_chain_chainnode["angleMode"] = ChainNodeData.angleMode
	targetObject.re_chain_chainnode.collisionShape = str(ChainNodeData.collisionShape)
	targetObject.re_chain_chainnode.attachType = ChainNodeData.attachType
	targetObject.re_chain_chainnode.rotationType = ChainNodeData.rotationType
	targetObject.re_chain_chainnode.gravityCoef = ChainNodeData.gravityCoef
	if isChain2:
		targetObject.re_chain_chainnode.basePos = ChainNodeData.basePos
	
def rotationAsQuaternion(obj):
	#The quaternion switching rotation_mode to QUATERNION would give, without switching it (export must not change the scene)
	if obj.rotation_mode == "QUATERNION":
		return obj.rotation_quaternion
	if obj.rotation_mode == "AXIS_ANGLE":
		#Blender's axis_angle_to_quat step by step in single precision; mathutils.Quaternion(axis,angle) wraps the angle first, which changes the last bits
		#Matches except for the odd last-bit difference in the cosine
		toFloat = lambda value: struct.unpack("f",struct.pack("f",value))[0]
		angle,axisX,axisY,axisZ = obj.rotation_axis_angle
		lengthSquared = toFloat(toFloat(toFloat(axisX*axisX) + toFloat(axisY*axisY)) + toFloat(axisZ*axisZ))
		if lengthSquared <= 1.0e-35:
			return (1.0,0.0,0.0,0.0)
		inverseLength = toFloat(1.0 / toFloat(math.sqrt(lengthSquared)))
		halfAngle = toFloat(0.5 * angle)
		sine = toFloat(math.sin(halfAngle))
		return (toFloat(math.cos(halfAngle)),toFloat(toFloat(axisX*inverseLength)*sine),toFloat(toFloat(axisY*inverseLength)*sine),toFloat(toFloat(axisZ*inverseLength)*sine))
	return obj.rotation_euler.to_quaternion()

def setChainNodeData(ChainNodeData,targetObject, isChain2 = False):
	ChainNodeData.angleLimitRad = targetObject.re_chain_chainnode.angleLimitRad 
	ChainNodeData.angleLimitDistance = targetObject.re_chain_chainnode.angleLimitDistance 
	ChainNodeData.angleLimitRestitution = targetObject.re_chain_chainnode.angleLimitRestitution 
	ChainNodeData.angleLimitRestituteStopSpeed = targetObject.re_chain_chainnode.angleLimitRestituteStopSpeed 
	ChainNodeData.collisionRadius = targetObject.re_chain_chainnode.collisionRadius * targetObject.scale[0]
	ChainNodeData.collisionFilterFlags = targetObject.re_chain_chainnode.collisionFilterFlags
	ChainNodeData.capsuleStretchRate0 = targetObject.re_chain_chainnode.capsuleStretchRate0 
	ChainNodeData.capsuleStretchRate1 = targetObject.re_chain_chainnode.capsuleStretchRate1 
	ChainNodeData.attrFlags = int(targetObject.re_chain_chainnode.attrFlags)
	ChainNodeData.windCoef = targetObject.re_chain_chainnode.windCoef 
	ChainNodeData.angleMode = int(targetObject.re_chain_chainnode.angleMode)
	ChainNodeData.collisionShape = int(targetObject.re_chain_chainnode.collisionShape)
	ChainNodeData.attachType = targetObject.re_chain_chainnode.attachType 
	ChainNodeData.rotationType = targetObject.re_chain_chainnode.rotationType
	ChainNodeData.gravityCoef = targetObject.re_chain_chainnode.gravityCoef

	for child in objChildren(targetObject):
		if child.get("TYPE",None) == "RE_CHAIN_NODE_FRAME":
			frame = child
	frameRotation = rotationAsQuaternion(frame)
	ChainNodeData.angleLimitDirectionX = frameRotation[1]
	ChainNodeData.angleLimitDirectionY = frameRotation[2]
	ChainNodeData.angleLimitDirectionZ = frameRotation[3]
	ChainNodeData.angleLimitDirectionW = frameRotation[0]
	if isChain2:
		ChainNodeData.basePos = (targetObject.re_chain_chainnode.basePos[0],targetObject.re_chain_chainnode.basePos[1],targetObject.re_chain_chainnode.basePos[2])
class chainJigglePropertyGroup(bpy.types.PropertyGroup):
	'''range: FloatVectorProperty(
		name = "Jiggle Range",
		description="Jiggle Range",#TODO Add description
		#default = (0.0,0.0,0.0),
		step = .1,
		subtype = "XYZ",
		)
	rangeOffset: FloatVectorProperty(
		name = "Jiggle Range Offset",
		description="Jiggle Range Offset",#TODO Add description
		#default = (0.0,0.0,0.0),
		step = .1,
		subtype = "XYZ"
		)
	rangeAxis: FloatVectorProperty(
		name = "Jiggle Range Axis",
		description="Jiggle Range Axis",#TODO Add description
		#default = (0.0,0.0,0.0,1.0),
		step = .1,
		subtype = "QUATERNION"
		)'''
	rangeShape: EnumProperty(
		name="Collision Shape",
		description="Apply Data to attribute.",
		items=[ ("0", "ChainJiggleRangeShape_None", ""),
				("1", "ChainJiggleRangeShape_OBB", ""),
				("2", "ChainJiggleRangeShape_Sphere", ""),
				("3", "ChainJiggleRangeShape_Cone", ""),
			   ]
		)
	springForce: FloatProperty(
		name = "Spring Force",
		description = "Jiggle Spring Force",#TODO Add description
		default = 0.00,
		soft_min=0.000,
		soft_max=1.000
		)
	gravityCoef: FloatProperty(
		name = "Gravity Coefficient",
		description = "Jiggle Gravity Coefficient",#TODO Add description
		default = 0.00,
		soft_min=0.000,
		soft_max=1.000
		)
	damping: FloatProperty(
		name = "Damping",
		description = "Jiggle Damping",#TODO Add description
		default = 0.00,
		soft_min=0.000,
		soft_max=1.000
		)
	attrFlags: IntProperty(
		name="Attribute Flags",
		description="Controls how chain groups interact. Also affects whether nodes can collide",
		default = 0,
		)
	windCoef: FloatProperty(
		name = "Wind Coefficient",
		description = "Wind Coefficient",#TODO Add description
		default = 0.00,
		soft_min=0.000,
		soft_max=1.000
		)
def getChainJiggle(ChainJiggleData,targetObject):
	#Done manually to be able to account for chain version differences eventually
	targetObject.re_chain_chainjiggle.rangeShape = str(ChainJiggleData.rangeShape)
	targetObject.re_chain_chainjiggle.springForce = ChainJiggleData.springForce
	targetObject.re_chain_chainjiggle.gravityCoef = ChainJiggleData.gravityCoef
	targetObject.re_chain_chainjiggle.damping = ChainJiggleData.damping
	targetObject.re_chain_chainjiggle.attrFlags = ChainJiggleData.attrFlags
	targetObject.re_chain_chainjiggle.windCoef = ChainJiggleData.windCoef
	

def setChainJiggleData(ChainJiggleData,targetObject):
	ChainJiggleData.rangeX = targetObject.scale[0]
	ChainJiggleData.rangeY = targetObject.scale[1]
	ChainJiggleData.rangeZ = targetObject.scale[2]

	ChainJiggleData.rangeOffsetX = targetObject.location[0]
	ChainJiggleData.rangeOffsetY = targetObject.location[1]
	ChainJiggleData.rangeOffsetZ = targetObject.location[2]

	ChainJiggleData.rangeAxisX = targetObject.rotation_quaternion[1]
	ChainJiggleData.rangeAxisY = targetObject.rotation_quaternion[2]
	ChainJiggleData.rangeAxisZ = targetObject.rotation_quaternion[3]
	ChainJiggleData.rangeAxisW = targetObject.rotation_quaternion[0]

	ChainJiggleData.rangeShape = int(targetObject.re_chain_chainjiggle.rangeShape)
	ChainJiggleData.springForce = targetObject.re_chain_chainjiggle.springForce
	ChainJiggleData.gravityCoef = targetObject.re_chain_chainjiggle.gravityCoef
	ChainJiggleData.damping = targetObject.re_chain_chainjiggle.damping
	ChainJiggleData.attrFlags = targetObject.re_chain_chainjiggle.attrFlags
	ChainJiggleData.windCoef = targetObject.re_chain_chainjiggle.windCoef

class collisionSubDataPropertyGroup(bpy.types.PropertyGroup):
	pos: FloatVectorProperty(
		name = "Collision Offset",
		description="Set the positional offset of the collision from the bone",
		#default = (0.0,0.0,0.0),
		step = .1,
		subtype = "XYZ",
		)
	pairPos: FloatVectorProperty(
		name = "End Collision Offset",
		description="Set the collision offset from the end bone for collision capsules",
		#default = (0.0,0.0,0.0),
		step = .1,
		subtype = "XYZ",
		)
	rotOffset: FloatVectorProperty(
		name = "Rotation Offset",
		description="Set collision rotation (Quaternion)",
		#default = (1.0,0.0,0.0),
		size = 4,
		subtype = "QUATERNION",
		)
	radius: FloatProperty(
		name = "Radius",
		description = "Radius",#TODO Add description
		default = 0.00,
		update = update_CollisionRadius,
		step = .1,
		soft_min = 0.00
		)
	id: IntProperty(
		name = "ID",
		description = "Unknown Collision Value",#TODO Add description
		default = 0,
		)
	unknSubCollisionData0: IntProperty(
		name = "Unknown Collision Sub Data 0",
		description = "Unknown Collision Value",#TODO Add description
		default = 0,
		)
	unknSubCollisionData1: IntProperty(
		name = "Unknown Collision Sub Data 1",
		description = "Unknown Collision Value",#TODO Add description
		default = 0,
		)
	unknSubCollisionData2: IntProperty(
		name = "Unknown Collision Sub Data 2",
		description = "Unknown Collision Value",#TODO Add description
		default = 0,
		)
	unknSubCollisionData3: IntProperty(
		name = "Unknown Collision Sub Data 3",
		description = "Unknown Collision Value",#TODO Add description
		default = 0,
		)

#chain2 reads the collision's rotation order field as an Exe Order gate. It is drawn as a number over the same data:
#0 to 5 in Rotation Order, any other value in the object's raw file value, as import keeps it
def getMinExeOrder(self):
	value = self.get("rotationOrder",0)
	obj = self.id_data
	if value == 0 and type(obj).__name__ == "Object" and FILE_ROTATION_ORDER in obj:
		return obj[FILE_ROTATION_ORDER]
	return value

def setMinExeOrder(self,value):
	obj = self.id_data
	isObject = type(obj).__name__ == "Object"
	if 0 <= value <= 5 or not isObject:
		self["rotationOrder"] = min(max(value,0),5)
		if isObject and FILE_ROTATION_ORDER in obj:
			del obj[FILE_ROTATION_ORDER]
	else:
		self["rotationOrder"] = 0
		obj[FILE_ROTATION_ORDER] = value

class chainCollisionPropertyGroup(bpy.types.PropertyGroup):
	rotationOrder: EnumProperty(
		name="Rotation Order",
		description="Apply Data to attribute.\nVersion 48 and above only",
		items=[ ("0", "RotationOrder_XYZ", ""),
				("1", "RotationOrder_YZX", ""),
				("2", "RotationOrder_ZXY", ""),
				("3", "RotationOrder_ZYX", ""),
				("4", "RotationOrder_YXZ", ""),
				("5", "RotationOrder_XZY", ""),
			   ]
		)
	minExeOrder: IntProperty(
		name="Min Exe Order",
		description="Groups whose Exe Order is below this skip this collision shape; 0 lets every group collide. It gates only the groups of this file",
		get = getMinExeOrder,
		set = setMinExeOrder,
		min = 0,
		)
	collisionOffset: FloatVectorProperty(
		name = "Collision Offset",
		description="Set the positional offset of the collision from the bone",
		#default = (0.0,0.0,0.0),
		step = .1,
		subtype = "XYZ",
		update = update_CollisionOffset
		)
	endCollisionOffset: FloatVectorProperty(
		name = "End Collision Offset",
		description="Set the collision offset from the end bone for collision capsules",
		#default = (0.0,0.0,0.0),
		step = .1,
		subtype = "XYZ",
		update = update_EndCollisionOffset
		)
	radius: FloatProperty(
		name = "Radius",
		description = "Radius",#TODO Add description
		default = 0.00,
		update = update_CollisionRadius,
		step = .1,
		soft_min = 0.00
		)
	endRadius: FloatProperty(
		name = "End Radius",
		description = "Radius of end of capsule. Collision shape must be set to tapered capsule for this to do anything\nVersion 46 and above only",#TODO Add description
		default = 0.00,
		update = update_EndCollisionRadius,
		step = .1,
		soft_min = 0.00
		)
	lerp: FloatProperty(
		name = "Lerp",
		description = "Lerp",#TODO Add description
		default = 0.00,
		)
	chainCollisionShape: EnumProperty(
		name="Chain Collision Shape",
		description="The chain's own (model) collision shapes; this list is NOT the CLSP shape kinds (0 sphere, 1 capsule, 2 box, 3 tapered capsule, 4 plane)",
		items=[ ("0", "ChainCollisionShape_None", ""),
				("1", "ChainCollisionShape_Sphere", "MH Wilds reads the joint only, not the pair joint"),
				("2", "ChainCollisionShape_Capsule", ""),
				("3", "ChainCollisionShape_OBB", "MH Wilds reads the joint only, not the radius, end radius or pair joint"),
				("4", "ChainCollisionShape_Plane", ""),
				("5", "ChainCollisionShape_TaperedCapsule", ""),
				("6", "ChainCollisionShape_LineSphere", "MH Wilds does not support this shape: it never collides"),
				("7", "ChainCollisionShape_LerpSphere", "MH Wilds does not support this shape: it never collides"),
			   ]
		)
	subDataCount: IntProperty(
		name = "Sub Data Count",
		description = "Sub Data Count",#TODO Add description
		default = 0,
		min = 0,
		max = 1,#Max shouldn't be 1 but I would have to rewrite the way subdata works otherwise. Barely anything has a subdata count of more than 1 so I don't think it matters
		)
	collisionFilterFlags: IntProperty(
		name="Collision Filter Flags",
		description="Controls how collisions will interact with surroundings",
		default = -1,
		)
	"""
	subDataFlag: IntProperty(
		name = "Use Sub Data Flag",
		description = "Set to 1 to enable subdata",
		default = -1,
		min = -1,
		max = 1,
		)
	"""
	
	#CLSP
	clspBitFlag0: IntProperty(
		name = "CLSP BitFlag A",
		description = "Flags for exported .clsp files, has no effect on chain files",#TODO Add description
		default = 0,
		)
	clspBitFlag1: IntProperty(
		name = "CLSP BitFlag B",
		description = "Flags for exported .clsp files, has no effect on chain files",#TODO Add description
		default = 0,
		)

FILE_ROTATION_ORDER = "fileRotationOrder"
def getChainCollision(ChainCollisionData,targetObject,isChain2 = False):
	#Done manually to be able to account for chain version differences eventually
	#A value the enum doesn't have (shipped files have -1) is kept as is and written back while the enum is left at 0
	if str(ChainCollisionData.rotationOrder) in ("0","1","2","3","4","5"):
		targetObject.re_chain_chaincollision.rotationOrder = str(ChainCollisionData.rotationOrder)
	else:
		targetObject.re_chain_chaincollision.rotationOrder = "0"
		targetObject[FILE_ROTATION_ORDER] = toSigned32(ChainCollisionData.rotationOrder)
	targetObject.re_chain_chaincollision.radius = ChainCollisionData.radius
	targetObject.re_chain_chaincollision.endRadius = ChainCollisionData.endRadius
	targetObject.re_chain_chaincollision.lerp = ChainCollisionData.lerp
	targetObject.re_chain_chaincollision.chainCollisionShape = str(ChainCollisionData.chainCollisionShape)
	targetObject.re_chain_chaincollision.subDataCount = ChainCollisionData.subDataCount
	targetObject.re_chain_chaincollision.collisionFilterFlags = ChainCollisionData.collisionFilterFlags
	
	if ChainCollisionData.subDataCount >= 1:
		targetObject.re_chain_collision_subdata.pos = (ChainCollisionData.subData.posX,ChainCollisionData.subData.posY,ChainCollisionData.subData.posZ)
		targetObject.re_chain_collision_subdata.pairPos = (ChainCollisionData.subData.pairPosX,ChainCollisionData.subData.pairPosY,ChainCollisionData.subData.pairPosZ)
		targetObject.re_chain_collision_subdata.rotOffset = (ChainCollisionData.subData.rotOffsetW,ChainCollisionData.subData.rotOffsetX,ChainCollisionData.subData.rotOffsetY,ChainCollisionData.subData.rotOffsetZ)
		targetObject.re_chain_collision_subdata.radius = ChainCollisionData.subData.radius
		targetObject.re_chain_collision_subdata.id = ChainCollisionData.subData.id
		targetObject.re_chain_collision_subdata.unknSubCollisionData0 = ChainCollisionData.subData.unknSubCollisionData0
		targetObject.re_chain_collision_subdata.unknSubCollisionData1 = ChainCollisionData.subData.unknSubCollisionData1
		targetObject.re_chain_collision_subdata.unknSubCollisionData2 = ChainCollisionData.subData.unknSubCollisionData2
		targetObject.re_chain_collision_subdata.unknSubCollisionData3 = ChainCollisionData.subData.unknSubCollisionData3

def setChainCollisionData(ChainCollisionData,targetObject,isChain2 = False,syncUI = True):
	#syncUI off leaves the collision's properties as they are (wd_api exports without writing to the scene)
	ChainCollisionData.rotationOrder = int(targetObject.re_chain_chaincollision.rotationOrder)
	if FILE_ROTATION_ORDER in targetObject and ChainCollisionData.rotationOrder == 0:
		ChainCollisionData.rotationOrder = targetObject[FILE_ROTATION_ORDER] & 0xFFFFFFFF
	ChainCollisionData.radius = targetObject.scale[0]
	ChainCollisionData.endRadius = targetObject.re_chain_chaincollision.endRadius
	ChainCollisionData.lerp = targetObject.re_chain_chaincollision.lerp
	ChainCollisionData.chainCollisionShape = int(targetObject.re_chain_chaincollision.chainCollisionShape)
	ChainCollisionData.subDataCount = targetObject.re_chain_chaincollision.subDataCount 
	ChainCollisionData.collisionFilterFlags = targetObject.re_chain_chaincollision.collisionFilterFlags
	
	
	
	#ChainCollisionData.posX = targetObject.re_chain_chaincollision.collisionOffset[0]
	#ChainCollisionData.posY = targetObject.re_chain_chaincollision.collisionOffset[1]
	#ChainCollisionData.posZ = targetObject.re_chain_chaincollision.collisionOffset[2]
	ChainCollisionData.posX = targetObject.location[0]
	ChainCollisionData.posY = targetObject.location[1]
	ChainCollisionData.posZ = targetObject.location[2]
	
	ChainCollisionData.pairPosX = targetObject.re_chain_chaincollision.endCollisionOffset[0]
	ChainCollisionData.pairPosY = targetObject.re_chain_chaincollision.endCollisionOffset[1]
	ChainCollisionData.pairPosZ = targetObject.re_chain_chaincollision.endCollisionOffset[2]
	if targetObject.get("TYPE",None) in SHAPE_OBJECT_TYPES:
		#Box: pos, rotOffset, pairPos (half extents) from the object; plane: pos and rotOffset (normal +Y), pairPos the file's
		isBox = targetObject["TYPE"] == "RE_CHAIN_COLLISION_BOX"
		ChainCollisionData.chainCollisionShape = 3 if isBox else 4
		ChainCollisionData.radius = targetObject.re_chain_chaincollision.radius
		ChainCollisionData.jointNameHash,location,rotation,halfExtents = chainShapeData(targetObject)
		ChainCollisionData.pairJointNameHash = pairJointHash(targetObject,ChainCollisionData.jointNameHash,0)
		ChainCollisionData.posX,ChainCollisionData.posY,ChainCollisionData.posZ = location
		ChainCollisionData.rotOffsetW,ChainCollisionData.rotOffsetX,ChainCollisionData.rotOffsetY,ChainCollisionData.rotOffsetZ = rotation
		if isBox:
			ChainCollisionData.pairPosX,ChainCollisionData.pairPosY,ChainCollisionData.pairPosZ = halfExtents
	elif targetObject.get("TYPE",None) != "RE_CHAIN_COLLISION_CAPSULE_ROOT":
		ChainCollisionData.jointNameHash = hash_wide(targetObject.constraints["BoneName"].subtarget)
		ChainCollisionData.rotOffsetX = targetObject.rotation_quaternion[1]
		ChainCollisionData.rotOffsetY = targetObject.rotation_quaternion[2]
		ChainCollisionData.rotOffsetZ = targetObject.rotation_quaternion[3]
		ChainCollisionData.rotOffsetW = targetObject.rotation_quaternion[0]
		if syncUI:
			targetObject.re_chain_chaincollision.collisionOffset = targetObject.location
			targetObject.re_chain_chaincollision.radius = targetObject.scale[0]
	else:
		startCapsule = None
		endCapsule = None
		for child in objChildren(targetObject):
			if child.get("TYPE",None) == "RE_CHAIN_COLLISION_CAPSULE_START":
				startCapsule = child
			elif child.get("TYPE",None) == "RE_CHAIN_COLLISION_CAPSULE_END":
				endCapsule = child
				
		if startCapsule != None:
			ChainCollisionData.radius = startCapsule.scale[0]
			boneName = startCapsule.constraints["BoneName"].subtarget
			if boneName.startswith("b") and ":" in boneName:
				boneName = boneName.split(":",1)[1]
			ChainCollisionData.jointNameHash = hash_wide(boneName)		
			ChainCollisionData.rotOffsetX = startCapsule.rotation_quaternion[1]
			ChainCollisionData.rotOffsetY = startCapsule.rotation_quaternion[2]
			ChainCollisionData.rotOffsetZ = startCapsule.rotation_quaternion[3]
			ChainCollisionData.rotOffsetW = startCapsule.rotation_quaternion[0]
			ChainCollisionData.posX = startCapsule.location[0]
			ChainCollisionData.posY = startCapsule.location[1]
			ChainCollisionData.posZ = startCapsule.location[2]
			#Update UI value if the user moved the collision via the grab tool
			if syncUI:
				targetObject.re_chain_chaincollision.collisionOffset = startCapsule.location
				targetObject.re_chain_chaincollision.radius = startCapsule.scale[0]
		if endCapsule != None:
			if ChainCollisionData.chainCollisionShape == 5:
				ChainCollisionData.endRadius = endCapsule.scale[0]
				if syncUI:
					targetObject.re_chain_chaincollision.endRadius = endCapsule.scale[0]
			boneName = endCapsule.constraints["BoneName"].subtarget
			if boneName.startswith("b") and ":" in boneName:
				boneName = boneName.split(":",1)[1]
			ChainCollisionData.pairJointNameHash = hash_wide(boneName)
			ChainCollisionData.pairPosX = endCapsule.location[0]
			ChainCollisionData.pairPosY = endCapsule.location[1]
			ChainCollisionData.pairPosZ = endCapsule.location[2]
			#Update UI value if the user moved the collision via the grab tool
			if syncUI:
				targetObject.re_chain_chaincollision.endCollisionOffset = endCapsule.location
		else:
			ChainCollisionData.pairPosX = 0.0
			ChainCollisionData.pairPosY = 0.0
			ChainCollisionData.pairPosZ = 0.0
			ChainCollisionData.pairJointNameHash = 0
	
	ChainCollisionData.subDataCount = targetObject.re_chain_chaincollision.subDataCount
	if targetObject.re_chain_chaincollision.subDataCount:
		ChainCollisionData.subData.posX = targetObject.re_chain_collision_subdata.pos[0]
		ChainCollisionData.subData.posY = targetObject.re_chain_collision_subdata.pos[1]
		ChainCollisionData.subData.posZ = targetObject.re_chain_collision_subdata.pos[2]
		ChainCollisionData.subData.pairPosX = targetObject.re_chain_collision_subdata.pairPos[0]
		ChainCollisionData.subData.pairPosY = targetObject.re_chain_collision_subdata.pairPos[1]
		ChainCollisionData.subData.pairPosZ = targetObject.re_chain_collision_subdata.pairPos[2]
		ChainCollisionData.subData.rotOffsetX = targetObject.re_chain_collision_subdata.rotOffset[1]
		ChainCollisionData.subData.rotOffsetY = targetObject.re_chain_collision_subdata.rotOffset[2]
		ChainCollisionData.subData.rotOffsetZ = targetObject.re_chain_collision_subdata.rotOffset[3]
		ChainCollisionData.subData.rotOffsetW = targetObject.re_chain_collision_subdata.rotOffset[0]
		ChainCollisionData.subData.radius = targetObject.re_chain_collision_subdata.radius
		ChainCollisionData.subData.id = targetObject.re_chain_collision_subdata.id
		ChainCollisionData.subData.unknSubCollisionData0 = targetObject.re_chain_collision_subdata.unknSubCollisionData0
		ChainCollisionData.subData.unknSubCollisionData1 = targetObject.re_chain_collision_subdata.unknSubCollisionData1
		ChainCollisionData.subData.unknSubCollisionData2 = targetObject.re_chain_collision_subdata.unknSubCollisionData2
		ChainCollisionData.subData.unknSubCollisionData3 = targetObject.re_chain_collision_subdata.unknSubCollisionData3

class chainLinkCollisionNodePropertyGroup(bpy.types.PropertyGroup):
	collisionRadius: FloatProperty(
		name = "Collision Radius",
		description = "Collision Radius",#TODO Add description
		default = 0.01,
		min=0.000,
		step = 0.01,
		update = update_ChainLinkCollisionRadius
		)
	collisionFilterFlags: IntProperty(
		name="Collision Filter Flags",
		description="Controls how collisions will interact with surroundings",
		default = 4,
		)

def getChainLinkCollisionNode(ChainLinkNodeData,targetObject,isChain2 = False):
	#Done manually to be able to account for chain version differences eventually
	targetObject.re_chain_chainlink.collisionRadius = ChainLinkNodeData.collisionRadius
	targetObject.re_chain_chainlink.collisionFilterFlags = ChainLinkNodeData.collisionFilterFlags
	

def setChainLinkCollisionNodeData(ChainLinkNodeData,targetObject,isChain2 = False):
	#TODO get chain group links
	ChainLinkNodeData.collisionRadius = targetObject.re_chain_chainlink_collision.collisionRadius 
	ChainLinkNodeData.collisionFilterFlags = targetObject.re_chain_chainlink_collision.collisionFilterFlags 

class chainLinkPropertyGroup(bpy.types.PropertyGroup):
	chainGroupAObject: StringProperty(
		name = "Chain Group A",
		description = "Chain Group A",#TODO Add description
		default = "",
		update = update_ChainGroupA
		)
	chainGroupBObject: StringProperty(
		name = "Chain Group B",
		description = "Chain Group B",#TODO Add description
		default = "",
		update = update_ChainGroupB
		)
	
	distanceShrinkLimitCoef: FloatProperty(
		name = "Distance Shrink Limit Coefficient",
		description = "With Stretch range: a straight pair may close down to this times its bind distance. Unused with Fixed length",
		default = 0.5,
		)
	distanceExpandLimitCoef: FloatProperty(
		name = "Distance Expand Limit Coefficient",
		description = "With Stretch range: a straight pair may open up to this times its bind distance. Unused with Fixed length",
		default = 1.00,
		)
	linkMode: EnumProperty(
		name="Link Mode",
		description="Which end the pairs are counted from",
		items = getLinkModes,
		update = update_LinkCollisionTargets
		)
	connectFlagBits: IntProperty(
		name="Connection Flags",
		description="Which node pairs are linked; use the button to tick them: the straight pairs A - B, and the two diagonals A - next B and next A - B. Diagonal pairs only pull (no push) and have no collision sphere; the link collisions belong to the straight pairs",
		default = 1,
		min = 0,
		max = 255,
		update = update_LinkCollisionTargets
		)
	linkAttrFlags: IntProperty(
		name="Link Attribute Flags",
		description="Bit flags; use the button to tick them. Stretch Range: a straight pair may move between Shrink and Expand times its bind distance; without it every pair keeps its bind distance",
		default = 0,
		min = 0,
		max = 65535,
		)
	skipGroupA: IntProperty(
		name = "Skip Group A",
		description = "Nodes of group A left out before pairing (off the root, or off the tip in Tip to root mode)",
		default = 0,
		min = 0,
		update = update_LinkCollisionTargets
		)
	skipGroupB: IntProperty(
		name = "Skip Group B",
		description = "Nodes of group B left out before pairing (off the root, or off the tip in Tip to root mode)",
		default = 0,
		min = 0,
		update = update_LinkCollisionTargets
		)
	linkOrder: EnumProperty(
		name="Link Pass",
		description="The chain step pass this link runs in",
		items=[ ("0", "Pass 0", ""),
				("1", "Pass 1", ""),
				("2", "Pass 2", ""),
				("3", "Pass 3", ""),
				("4", "Pass 4", ""),
				("5", "Pass 5", ""),
			   ]
		)
	#Chain2 (MH Wilds and newer)
	clspFlags0: IntProperty(
		name = "CLSP Flags A",
		description="Bitflag that determines what CLSP Tag Groups the link collision collides with. Usually the union of the two chain groups' CLSP Flags A.\nChain2 version 14 and above only",
		default = -1,
		)
	clspFlags1: IntProperty(
		name = "CLSP Flags B",
		description="Bitflag that determines what CLSP Tag Groups of other objects the link collision collides with. Usually 0.\nChain2 version 14 and above only",
		default = -1,
		)
def getChainLink(ChainLinkData,targetObject,isChain2 = False):
	#Done manually to be able to account for chain version differences eventually
	targetObject.re_chain_chainlink.distanceShrinkLimitCoef = ChainLinkData.distanceShrinkLimitCoef
	targetObject.re_chain_chainlink.distanceExpandLimitCoef = ChainLinkData.distanceExpandLimitCoef
	targetObject.re_chain_chainlink.linkMode = str(ChainLinkData.linkMode)
	targetObject.re_chain_chainlink.connectFlagBits = ChainLinkData.connectFlags
	targetObject.re_chain_chainlink.linkAttrFlags = ChainLinkData.linkAttrFlags
	targetObject.re_chain_chainlink.skipGroupA = ChainLinkData.skipGroupA
	targetObject.re_chain_chainlink.skipGroupB = ChainLinkData.skipGroupB
	targetObject.re_chain_chainlink.linkOrder = str(ChainLinkData.linkOrder)
	targetObject.re_chain_chainlink.clspFlags0 = getattr(ChainLinkData,"clspFlags0",-1)
	targetObject.re_chain_chainlink.clspFlags1 = getattr(ChainLinkData,"clspFlags1",-1)


def setChainLinkData(ChainLinkData,targetObject,isChain2 = False):
	#TODO get chain group links
	ChainLinkData.distanceShrinkLimitCoef = targetObject.re_chain_chainlink.distanceShrinkLimitCoef
	ChainLinkData.distanceExpandLimitCoef = targetObject.re_chain_chainlink.distanceExpandLimitCoef
	ChainLinkData.linkMode = int(targetObject.re_chain_chainlink.linkMode)
	ChainLinkData.connectFlags = targetObject.re_chain_chainlink.connectFlagBits
	ChainLinkData.linkAttrFlags = targetObject.re_chain_chainlink.linkAttrFlags
	ChainLinkData.skipGroupA = targetObject.re_chain_chainlink.skipGroupA
	ChainLinkData.skipGroupB = targetObject.re_chain_chainlink.skipGroupB
	ChainLinkData.linkOrder = int(targetObject.re_chain_chainlink.linkOrder)
	if hasattr(ChainLinkData,"clspFlags0"):#Chain2LinkData only
		ChainLinkData.clspFlags0 = targetObject.re_chain_chainlink.clspFlags0
		ChainLinkData.clspFlags1 = targetObject.re_chain_chainlink.clspFlags1

		
class chainClipboardPropertyGroup(bpy.types.PropertyGroup):
	re_chain_type : StringProperty(default="NONE", options={'HIDDEN'})
	re_chain_type_name : StringProperty(default="None", options={'HIDDEN'})
	re_chain_header : PointerProperty(type=chainHeaderPropertyGroup)
	re_chain_windsettings : PointerProperty(type=chainWindSettingsPropertyGroup)
	re_chain_chainsettings : PointerProperty(type=chainSettingsPropertyGroup)
	re_chain_chaingroup : PointerProperty(type=chainGroupPropertyGroup)
	re_chain_chainsubgroup : PointerProperty(type=chainSubGroupPropertyGroup)
	re_chain_chainnode : PointerProperty(type=chainNodePropertyGroup)
	re_chain_chainjiggle : PointerProperty(type=chainJigglePropertyGroup)
	re_chain_collision_subdata : PointerProperty(type=collisionSubDataPropertyGroup)
	re_chain_chaincollision : PointerProperty(type=chainCollisionPropertyGroup)
	re_chain_chainlink : PointerProperty(type=chainLinkPropertyGroup)
	re_chain_chainlink_collision : PointerProperty(type=chainLinkCollisionNodePropertyGroup)
	frameOrientation: FloatVectorProperty(
		name = "Frame Orientation",
		size = 3,
		subtype = "XYZ"
		)


# Fields that were lists (enums) of bit values: a scene saved before they became integers keeps each one under its old name
# as the index into that list. (Link Attribute Flags and Chain Parameter Flags kept their names: their index was their value.)
LEGACY_FLAG_FIELDS = {
	"re_chain_header": [("errFlags", "errFlagBits", (0, 1, 2, 4))] +
		[(f"collisionFilterHit{i}", f"collisionFilterHitBits{i}", (0, 2, 4, 8, 12, 16, 32, 64, 110)) for i in range(8)],
	"re_chain_chainlink": [("connectFlags", "connectFlagBits", (1, 2, 4, 7, 3, 5, 6))],
}

# Fields renamed to the game's names, or away from a game name they did not hold: (old name, new name). The +0x72 field
# was named highFPSCalculateMode; the game's High FPS Calculate Mode is the +0x74 field, which was wilds_unkn1.
RENAMED_FIELDS = {
	"re_chain_header": [("highFPSCalculateMode", "restartDampingHoldIterations"), ("wilds_unkn1", "highFpsCalculateMode")],
}

def migrateRenamedFields(propertyGroup, groupName):
	count = 0
	for oldName, newName in RENAMED_FIELDS.get(groupName, ()):
		value = propertyGroup.get(oldName)
		if value is None:
			continue
		if isinstance(value, int):
			#Raw, as import stores it: High FPS Calculate Mode is now an enum that also lists a value outside it
			propertyGroup[newName] = value
		del propertyGroup[oldName]
		count += 1
	return count

def migrateFlagFields(scene=None):
	"""Move the old list fields of every chain object to their integer fields, and renamed fields to their new names. Safe to
	run again: an old field is removed once moved."""
	count = 0
	for groupName in RENAMED_FIELDS:
		for obj in bpy.data.objects:
			propertyGroup = getattr(obj, groupName, None)
			if propertyGroup is not None:
				count += migrateRenamedFields(propertyGroup, groupName)
		for sceneData in bpy.data.scenes:#The clipboard
			clipboard = getattr(sceneData, "re_chain_clipboard", None)
			if clipboard is not None:
				count += migrateRenamedFields(getattr(clipboard, groupName), groupName)
	for obj in bpy.data.objects:
		for groupName, fields in LEGACY_FLAG_FIELDS.items():
			propertyGroup = getattr(obj, groupName, None)
			if propertyGroup is None:
				continue
			for oldName, newName, values in fields:
				index = propertyGroup.get(oldName)
				if index is None:
					continue
				if isinstance(index, int) and 0 <= index < len(values):
					setattr(propertyGroup, newName, values[index])
				del propertyGroup[oldName]
				count += 1
	return count
