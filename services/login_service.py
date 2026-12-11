import uuid

from sqlalchemy.orm import Session

from models.login_model import Login
from models.response_model import Response_Model
from models.user_model import User, UserRequest
from repositories.admin_repository import AdminRepository
from repositories.login_repository import LoginRepository
from repositories.coach_repository import CoachRepository
from repositories.learner_repository import LearnerRepository
import utils.constants as constants
import utils.utils as utils

class LoginService:

    def __init__(self):
        self.repository = LoginRepository()
        self.coach_repository = CoachRepository()
        self.learner_repository = LearnerRepository()
        self.admin_repository = AdminRepository()
        

    def find_login(self, db: Session, username: str) -> Response_Model[Login]:
        res: Response_Model = Response_Model(status=constants.SUCCESS, message=utils.res_status_msg(constants.LOGIN, constants.SUCCESS), code="login_success")
        login = self.repository.find_coach_login(db, username)
        res.data = login
        return res

    def create_login_coach(self, db: Session, login_request: UserRequest) -> Response_Model[Login]:
        res: Response_Model = Response_Model(status=constants.SUCCESS, message=utils.res_status_msg(constants.LOGIN, constants.SUCCESS), code="login_success")

        find_user = self.coach_repository.find_user(db, login_request, isPassword=True)
        print(find_user)
        if not find_user:
            res.status = constants.ERROR
            res.message = utils.res_status_msg(constants.LOGIN, constants.ERROR, "Users does not exist or password not match")
            res.code = "login_invalid"
            return res
        find_login = self.repository.find_login_coach(db, login_request["username"])
        if find_login:
            res.status = constants.ERROR
            res.message = utils.res_status_msg(constants.LOGIN, constants.ERROR, "Login already exists")
            res.code = "login_exists"
            return res

        login_data: Login = Login(
            username=login_request["username"],
            session=self.generate_session_id()
        )

        result: User = self.repository.create_login_coach(db, login_data)
        if result:
            res.data = result
        return res 

    def create_login_learner(self, db: Session, login_request: UserRequest) -> Response_Model[Login]:
        res: Response_Model = Response_Model(status=constants.SUCCESS, message=utils.res_status_msg(constants.LOGIN, constants.SUCCESS), code="login_success")

        print(login_request)
        find_user = self.learner_repository.find_user(db, login_request, isPassword=True)
        print(find_user)
        if not find_user:
            print(2)
            res.status = constants.ERROR
            res.message = utils.res_status_msg(constants.LOGIN, constants.ERROR, "Users does not exist or password not match")
            res.code = "login_invalid"
            return res
        find_login = self.repository.find_login_learner(db, login_request["username"])
        if find_login:
            print(3)
            res.status = constants.ERROR
            res.message = utils.res_status_msg(constants.LOGIN, constants.ERROR, "Login already exists")
            res.code = "login_exists"
            return res
    
        login_data: Login = Login(
            username=login_request["username"],
            session=self.generate_session_id()
        )
    
        result: User = self.repository.create_login_learner(db, login_data)
        if result:
            res.data = result
        return res 

    def create_login_admin(self, db: Session, login_request: UserRequest) -> Response_Model[Login]:
        res: Response_Model = Response_Model(status=constants.SUCCESS, message=utils.res_status_msg(constants.LOGIN, constants.SUCCESS), code="login_success")

        find_user = self.admin_repository.find_user(db, login_request, isPassword=True)
        print(find_user)
        if not find_user:
            res.status = constants.ERROR
            res.message = utils.res_status_msg(constants.LOGIN, constants.ERROR, "Users does not exist or password not match")
            res.code = "login_invalid"
            return res
        find_login = self.repository.find_login_admin(db, login_request["username"])
        if find_login:
            res.status = constants.ERROR
            res.message = utils.res_status_msg(constants.LOGIN, constants.ERROR, "Login already exists")
            res.code = "login_exists"
            return res

        login_data: Login = Login(
            username=login_request["username"],
            session=self.generate_session_id()
        )

        result: User = self.repository.create_login_admin(db, login_data)
        if result:
            res.data = result
        return res 

    def logout_coach(self, db: Session, logout: dict) -> Response_Model[Login]:
        res: Response_Model = Response_Model(status=constants.SUCCESS, 
                                                  message=utils.res_status_msg(constants.LOGOUT, constants.SUCCESS), code="logout_success")
        find_login = self.repository.find_login_coach_by_session(db, logout["session"])
        if not find_login:
            res.status = constants.ERROR
            res.message =  utils.res_status_msg(constants.LOGOUT, constants.ERROR, "Login session does not exist")
            res.code = "session_not_found"
            return res 

        result: bool = self.repository.update_logout_coach(db, logout["session"])
        if result == False:
            res.status = constants.ERROR
            res.message = utils.res_status_msg(constants.LOGOUT, constants.ERROR)
            res.code = "logout_failed"

        return res
    
    
    def logout_learner(self, db: Session, logout: dict) -> Response_Model[Login]:
            res: Response_Model = Response_Model(status=constants.SUCCESS, 
                                                      message=utils.res_status_msg(constants.LOGOUT, constants.SUCCESS), code="logout_success")
            find_login = self.repository.find_login_learner_by_session(db, logout["session"])
            if not find_login:
                res.status = constants.ERROR
                res.message =  utils.res_status_msg(constants.LOGOUT, constants.ERROR, "Login session does not exist")
                res.code = "session_not_found"
                return res 
    
            result: bool = self.repository.update_logout_learner(db, logout["session"])
            if result == False:
                res.status = constants.ERROR
                res.message = utils.res_status_msg(constants.LOGOUT, constants.ERROR)
                res.code = "logout_failed"
    
            return res


    def logout_admin(self, db: Session, logout: dict) -> Response_Model[Login]:
        res: Response_Model = Response_Model(status=constants.SUCCESS, 
                                                  message=utils.res_status_msg(constants.LOGOUT, constants.SUCCESS), code="logout_success")
        find_login = self.repository.find_login_admin_by_session(db, logout["session"])
        if not find_login:
            res.status = constants.ERROR
            res.message =  utils.res_status_msg(constants.LOGOUT, constants.ERROR, "Login session does not exist")
            res.code = "session_not_found"
            return res 

        result: bool = self.repository.update_logout_admin(db, logout["session"])
        if result == False:
            res.status = constants.ERROR
            res.message = utils.res_status_msg(constants.LOGOUT, constants.ERROR)
            res.code = "logout_failed"

        return res

    def generate_session_id(self) -> str:
        return str(uuid.uuid4())