# -*- coding: utf-8 -*-
"""
Created on Sun Apr  2 10:45:16 2023

@author: YuQirui
"""
import pymunk
import pygame
import random
from Functions import Config as f
from Functions import Environment as e

setheight = 300

ballr = 15
ballscale = 1
ballcritic = 4000 * ballscale * ballscale

ballm = 1
ballelas = 1.5
ballfric = 0.1
bimg = pygame.image.load("./Resources/ball.png")


def radius():
    return ballr * ballscale * f.pitch_zoom()


def sprite(image):
    scale = ballscale * f.pitch_zoom()
    if scale == 1:
        return image
    return pygame.transform.smoothscale(image, tuple(round(n * scale) for n in image.get_size()))

def kickoff(body):
    """开场和下半场共用发球位置与初速度，不替换道具改变过的球体。"""
    from Functions import Obstacles
    body.position = e.pitch_width/2, Obstacles.kickoff_y(f.obstacle_layout, setheight)
    body.velocity = ((random.random()*30-15)*f.pitch_zoom(), (random.random()*50-50)*f.pitch_zoom())
    body.angle = body.angular_velocity = 0
    body.force = (0,0)
    body.torque = 0


def newball(space):
    body=pymunk.Body(ballm,100000*f.pitch_zoom()**2)
    shape=pymunk.Circle(body,radius())
    shape.elasticity= ballelas
    shape.friction= ballfric
    if f.mode == "Penalty":
        body.position=e.pitch_width/2,e.ground-shape.radius
        body.velocity =0,0
    else:
        kickoff(body)
    space.add(body,shape)
    return shape

def trajectory(ball,traj):
    traj.append((ball.body.position[0],ball.body.position[1]))
    if len(traj)>=f.trajtime:
        del traj[0]

def recreate(space,ball):
    loc = (ball.body.position[0],ball.body.position[1])
    vel = (ball.body.velocity[0],ball.body.velocity[1])
    body=pymunk.Body(ballm,100000*f.pitch_zoom()**2)
    body.position=loc[0],loc[1]
    body.velocity=vel[0],vel[1]
    shape=pymunk.Circle(body,radius())
    shape.elasticity= ball.elasticity
    shape.friction= ball.friction
    space.remove(ball, ball.body)
    space.add(body,shape)
    return shape

def ballphysics(ball):
    ball.body.mass = 1
    ball.elasticity = 1.5
    ball.friction = 0.1
